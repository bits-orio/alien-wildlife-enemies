-- The Vulcanus wave enemy (Cinder Mite) and, through
-- scripts/creatures/emberwing.lua, the flyer (Emberwing).
--
-- A wave: the land where the host says they come out (a basalt face, or
-- open ground out of sight) glows in a fissure, then the
-- mites burst out of it (calm: dull seams, a breathing ember halo on the
-- floor), gather a moment, flare up all at once (aggressive twin, warcry) and
-- swarm the target area, biting what the player built (awe-wildlife damage;
-- a host may make its walls immune). When the fight is over, or after a
-- while, they dull back to calm and dive back into the land they came from.
--
--   cinder.wave(surface, pos, size)   -> count coming out (capped)
--   cinder.flyer(surface, pos, size)  -> count dropping from the ceiling
--
-- CPU: nothing while none are out (a keyed bus tick, woken by the first
-- wave or flight, asleep again when the last is gone). While out: one step
-- every 30 ticks, a fixed budget of units per group per step. No damage or
-- death events: health, bite, scorch, voices, glow, light, pop and slag are
-- all in prototypes/cinder.lua. Visual extras (fissure, halo, breach,
-- burrow) only near a connected player.
--
-- The host is reached only through scripts/host.lua: host.emerge_point
-- (where waves come out, where flyers come down), host.pick_target (what to
-- bite), host.is_open, host.too_shallow. Filming scenes:
-- scripts/scenes/demo_cinder.lua.
local lib = require("scripts.creatures.cinder_lib")
local hash = require("scripts.lib.hash")
local edges = require("scripts.edges")
local ember = require("scripts.creatures.emberwing")

local host = lib.host
local cinder = {}

cinder.MITE, cinder.MITE_CALM = "awe-cinder-mite", "awe-cinder-mite-calm"
local MAX_WAVE = 24          -- mites per wave
local MAX_OUT = 60           -- mites out per surface
local POUR_PER_STEP = 4
local WARN_TICKS = 75
local GATHER_TICKS = 50      -- calm, gathered, before they flare up
local FIGHT_TICKS = 60 * 40
local RETREAT_TICKS = 60 * 15
local IDLE_STEPS = 4         -- steps with no unit busy before they leave
local S_PICK = 9311

local function ready() return prototypes.entity[cinder.MITE] ~= nil end
cinder.ready = ready

local BUS
local function wake() if BUS then BUS.wake("cinder") end end
ember.wake = wake

-- ── where they come out ────────────────────────────────────────────────────
-- The host says where (a cave host: the foot of the nearest rock face, at
-- least 4 tiles from the target so they have room; open country: out of the
-- ground out of sight, see scripts/host/defaults.lua).
local MIN_D, MAX_D = 4, 30
function cinder.wall_near(surface, p)
    return host.emerge_point(surface, p, "wall", MIN_D, MAX_D)
end

local function edge_tiles(surface, o, r) return edges.tiles(surface, o, r) end

local function out_on(surface)
    local n = 0
    for _, w in pairs(lib.st().waves) do
        if w.surface == surface then n = n + #w.units + w.pending end
    end
    return n
end

-- ── the wave ───────────────────────────────────────────────────────────────
-- opts: origin (wall spot), gather_ticks, fight_ticks, delay
function cinder.wave(surface, pos, size, opts)
    opts = opts or {}
    if not (ready() and surface and surface.valid) then return 0 end
    if host.too_shallow(surface, pos.x, pos.y) then return 0 end
    size = math.min(MAX_WAVE, math.max(0, math.floor(size or 8)), MAX_OUT - out_on(surface))
    if size <= 0 then return 0 end
    local origin = opts.origin or cinder.wall_near(surface, pos)
    if not origin then return 0 end
    local edges = edge_tiles(surface, origin, 3)
    if #edges == 0 then return 0 end
    local id = lib.new_id()
    local t0 = game.tick + (opts.delay or 0)
    local w = {
        id = id, surface = surface, target = { x = pos.x, y = pos.y }, origin = origin, edges = edges,
        pending = size, units = {}, halos = {}, phase = "warn", cursor = 1,
        pour_at = t0 + WARN_TICKS, gather_ticks = opts.gather_ticks or GATHER_TICKS,
        fight_ticks = opts.fight_ticks or FIGHT_TICKS, idle = 0,
        seed = (surface.map_gen_settings.seed + id * 7919) % 2147483647,
    }
    lib.st().waves[id] = w
    if lib.watched(surface, origin) then
        rendering.draw_animation { animation = "awe-cinder-fissure", target = origin, surface = surface,
            render_layer = "higher-object-above", animation_speed = 8 / WARN_TICKS, time_to_live = WARN_TICKS + 30 }
        lib.sound(surface, "awe-cindermite-idle", origin)
    end
    wake()
    log("AWE cinder wave #" .. id .. " of " .. size .. " from " .. math.floor(origin.x) .. "," .. math.floor(origin.y))
    return size
end

local function halo(w, u)
    if not lib.watched(w.surface, u.position) then return end
    w.halos[#w.halos + 1] = rendering.draw_animation { animation = "awe-cinder-halo", target = u, surface = w.surface,
        render_layer = "lower-object", animation_speed = 16 / 144 }   -- one breath every 2.4 s
end

local function clear_halos(w)
    for _, h in pairs(w.halos) do if h.valid then h.destroy() end end
    w.halos = {}
end

local function step_toward(o, t, d)
    local dx, dy = t.x - o.x, t.y - o.y
    local l = math.sqrt(dx * dx + dy * dy)
    if l < 1e-3 then return { x = o.x, y = o.y } end
    return { x = o.x + dx / l * d, y = o.y + dy / l * d }
end

local function pour(w, tick)
    local surface = w.surface
    local watched = lib.watched(surface, w.origin)
    local gather = step_toward(w.origin, w.target, 3)
    for k = 1, math.min(POUR_PER_STEP, w.pending) do
        local i = math.floor(hash.roll(w.seed, w.pending, tick + k, S_PICK) * #w.edges) + 1
        local e = w.edges[i]
        w.pending = w.pending - 1
        local p = surface.find_non_colliding_position(cinder.MITE_CALM, e, 2, 0.25)
        w.open = w.open or {}   -- tile answers for this wave's life (storage)
        if p and host.open_cached(w.open, surface, p.x, p.y) then
            local u = surface.create_entity { name = cinder.MITE_CALM, position = p, force = "enemy" }
            if u then
                w.units[#w.units + 1] = u
                if watched then lib.fx(surface, "awe-cinder-breach", p) end
                halo(w, u)
                u.commandable.set_command { type = defines.command.go_to_location, radius = 2.5,
                    destination = { x = gather.x + (k - 2) * 0.7, y = gather.y + (k % 2) * 0.8 }, distraction = defines.distraction.none }
            end
        end
    end
end

-- Bite what the host says is worth biting near it (walls and supports
-- never); nil when nothing is left in reach.
local function command_attack(w, u)
    local t = lib.pick_target(w, u)
    if t then
        u.commandable.set_command { type = defines.command.attack, target = t, distraction = defines.distraction.by_enemy }
        return true
    end
    return false
end

local function rouse(w, tick)
    w.phase = "fight"
    w.fight_until = tick + w.fight_ticks
    w.cursor = 1
    w.to_rouse = #w.units
    clear_halos(w)
    lib.sound(w.surface, "awe-cindermite-aggro", w.origin)
end

function cinder.retreat(w, tick)
    if w.phase == "retreat" then return end
    w.phase = "retreat"
    w.pending = 0
    w.retreat_until = tick + RETREAT_TICKS
    w.cursor = 1
    w.sent = {}
end

local function step_wave(w, tick)
    if w.phase == "warn" then
        if tick >= w.pour_at then w.phase = "pour" end
        return
    end
    if w.phase == "pour" then
        pour(w, tick)
        -- a hurt calm mite flares up at once
        lib.each_budget(w, function(u)
            if u.name == cinder.MITE_CALM and u.health < u.max_health then
                local n = lib.swap(u, cinder.MITE)
                if n then command_attack(w, n) end
                return n or false
            end
        end)
        if w.pending <= 0 then
            w.phase = "gather"
            w.rouse_at = tick + w.gather_ticks
        end
    elseif w.phase == "gather" then
        if tick >= w.rouse_at then rouse(w, tick) end
    end
    local n = lib.compact(w)
    if w.phase == "fight" then
        if tick >= w.fight_until then
            cinder.retreat(w, tick)
        else
            local busy = false
            lib.each_budget(w, function(u)
                if u.name == cinder.MITE_CALM then
                    local m = lib.swap(u, cinder.MITE)
                    if m then command_attack(w, m) end
                    busy = true
                    return m or false
                end
                if lib.busy(u) then
                    busy = true
                    lib.unstick(w, u, 2.5)
                elseif command_attack(w, u) then
                    busy = true
                end
            end)
            -- nothing left to bite for a while: they leave
            w.idle = busy and 0 or (w.idle + 1)
            if w.idle >= IDLE_STEPS then cinder.retreat(w, tick) end
        end
    end
    if w.phase == "retreat" then
        local late = tick >= w.retreat_until
        local watched = lib.watched(w.surface, w.origin)
        lib.each_budget(w, function(u)
            if u.name == cinder.MITE then
                u = lib.swap(u, cinder.MITE_CALM)
                if not u then return false end
                halo(w, u)
            end
            local key = u.unit_number
            local dest = w.sent[key]
            if not dest then
                local best, bd
                for _, e in pairs(w.edges) do
                    local d = (e.x - u.position.x) ^ 2 + (e.y - u.position.y) ^ 2
                    if not bd or d < bd then best, bd = e, d end
                end
                dest = best
                w.sent[key] = dest
                u.commandable.set_command { type = defines.command.go_to_location, destination = dest, radius = 0.8,
                    distraction = defines.distraction.none }
            end
            local p = u.position
            if late or (p.x - dest.x) ^ 2 + (p.y - dest.y) ^ 2 < 2.5 then
                if watched then lib.fx(w.surface, "awe-cinder-burrow", p) end
                w.sent[key] = nil
                u.destroy()
                return false
            end
            return u
        end)
        n = lib.compact(w)
    end
    if n == 0 and w.pending <= 0 and (w.phase == "fight" or w.phase == "retreat" or w.phase == "gather") then
        clear_halos(w)
        log("AWE cinder wave #" .. w.id .. " over (" .. w.phase .. ")")
        lib.st().waves[w.id] = nil
    end
end

function cinder.count(surface_index)
    local n = 0
    for _, w in pairs(lib.st().waves) do
        if not surface_index or w.surface.index == surface_index then n = n + #w.units + w.pending end
    end
    return n
end

function cinder.stop_all()
    local s = lib.st()
    for id, w in pairs(s.waves) do
        clear_halos(w)
        for _, u in pairs(w.units) do if u.valid then u.destroy() end end
        s.waves[id] = nil
    end
    ember.stop_all()
end

-- ── flyer ──────────────────────────────────────────────────────────────────
function cinder.flyer(surface, pos, size, opts)
    if not (surface and surface.valid) then return 0 end
    if host.too_shallow(surface, pos.x, pos.y) then return 0 end
    return ember.flight(surface, pos, size, opts)
end

-- ── tick ───────────────────────────────────────────────────────────────────
local function on_tick(ev)
    if ev.tick % lib.STEP ~= 0 then return end
    local s = storage.cinder
    if s then
        for id, w in pairs(s.waves) do
            if not w.surface.valid then s.waves[id] = nil else step_wave(w, ev.tick) end
        end
        ember.step(ev.tick)
    end
    if not s or (next(s.waves) == nil and next(s.flights) == nil) then BUS.sleep("cinder") end
end

function cinder.register(bus)
    BUS = bus
    bus.init(lib.st)
    bus.tick(on_tick, "cinder")
end

cinder.ember = ember
return cinder
