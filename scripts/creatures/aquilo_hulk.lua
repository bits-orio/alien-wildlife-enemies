-- The Glacier Hulk, Aquilo's boss.
--
-- A big unit (prototypes/aquilo.lua): the engine walks it, plays its
-- lumbering cycle and voices, swings the ground-pound (warmup frames lift the
-- fists, the slam lands with the hit) whose shockwave explosion deals the
-- damage and the chill, and plays its collapse (the corpse animation). This
-- file only does what the engine cannot:
--   1. warning: glowing cracks spread in the ice where it will break
--      out, a pulse and a groan (render objects with a time to live);
--   2. breakout: the ice bursts in blocks and snow, the hulk steps
--      out calm (cyan) and lumbers toward the noise;
--   3. mood: when it is hurt or finds a target it turns violet and hunts
--      (calm and hunting prototypes over the same sheets, swapped once);
--   4. aura and rime while a player is near: one long-lived drifting-snow
--      animation on it (frost mist added while it hunts), hoarfrost patches
--      (trivial smokes that fade on their own) where it walks;
--   5. frost-lock: each ground-pound's script trigger stops machines in the
--      ring for a few seconds (a bounded list, thawed by the step);
--   6. exit: after a while it walks back to where it came from and sinks in.
-- All of it runs from the module's 30-tick step, which returns before any
-- API call when no hulk is out.
local L = require("scripts.creatures.aquilo_lib")

local H = {}
H.TIERS = 3
function H.name(tier, hunting) return hunting and ("awe-glacier-hulk-" .. tier) or ("awe-glacier-hulk-calm-" .. tier) end
function H.ready() return prototypes.entity[H.name(1, true)] ~= nil end
H.MAX = 2                      -- hulks out at once per surface
local WARN = 200
local CALM_MAX = 60 * 12       -- calm at most this long before it turns on whatever is near
local LIFE = 60 * 150
local HUNT_MAX = 60 * 25
local FROZEN_TICKS = 60 * 4
local FROZEN_MAX = 48          -- machines frost-locked at once (all hulks)
local FROST_PER_POUND = 12
local FROST_TYPES = { "assembling-machine", "furnace", "mining-drill", "inserter", "lab", "ammo-turret",
    "electric-turret", "fluid-turret", "radar", "pump", "offshore-pump", "boiler", "generator", "roboport", "beacon" }

-- Plan a breakout toward `pos`: the warning starts now, the hulk comes out
-- after it. opts: warn_ticks, life, calm_ticks, salt. Returns the record.
function H.start(surface, pos, tier, opts)
    opts = opts or {}
    if not H.ready() then return nil end
    tier = math.max(1, math.min(H.TIERS, tier or 1))
    local wall = L.host.emerge_point(surface, pos, "wall", 7, 48)
    if not wall then return nil end
    local dx, dy = wall.x - pos.x, wall.y - pos.y
    local len = math.sqrt(dx * dx + dy * dy)
    local dir = len > 0.01 and { x = dx / len, y = dy / len } or { x = 0, y = -1 }
    local id = L.new_id()
    local warn = opts.warn_ticks or WARN
    local rec = {
        id = id, surface = surface, tier = tier, target = { x = pos.x, y = pos.y },
        wall = wall, dir = dir, face = { x = wall.x + dir.x * 0.8, y = wall.y + dir.y * 0.8 },
        phase = "warn", warn_until = game.tick + warn, life = opts.life or LIFE, calm_ticks = opts.calm_ticks or CALM_MAX,
        seed = (surface.map_gen_settings.seed + id * 7919) % 2147483647,
    }
    L.st().hulks[id] = rec
    L.wake()
    H.warn(rec, warn)
    log("AWE aquilo hulk #" .. id .. " tier " .. tier .. " wall " .. math.floor(wall.x) .. "," .. math.floor(wall.y))
    return rec
end

function H.warn(rec, ttl)
    local surface = rec.surface
    L.voice(surface, "glacierhulk", "tell", rec.face, 1)   -- the boss tell
    if not L.watched(surface, rec.face) then return end
    local f = rec.face
    rendering.draw_sprite { sprite = "awe-aquilo-cracks", surface = surface, target = f, time_to_live = ttl + 20,
        x_scale = 1.2, y_scale = 0.95, tint = L.premul(L.CALM, 0.9), render_layer = "higher-object-under",
        orientation = L.roll(rec.seed, 1, 2) }
    rendering.draw_animation { animation = "awe-aquilo-pulse", surface = surface, target = f, time_to_live = ttl + 20,
        animation_speed = 0.1, x_scale = 3, y_scale = 2.2, tint = L.premul(L.CALM, 0.7), render_layer = "light-effect" }
    rendering.draw_light { sprite = "utility/light_medium", surface = surface, target = f, time_to_live = ttl + 20,
        scale = 3, intensity = 0.7, color = L.CALM }
    for k = 1, 5 do
        surface.create_trivial_smoke { name = "awe-aquilo-snowpuff",
            position = { f.x + (L.roll(rec.seed, k, 3) - 0.5) * 2.5, f.y + (L.roll(rec.seed, k, 4) - 0.5) * 2 } }
    end
    for _, player in pairs(game.connected_players) do
        if player.surface == surface and L.dist2(player.position, f) < 70 * 70 then
            player.create_local_flying_text { text = "The ice groans and cracks...", position = { f.x, f.y - 1.5 },
                color = { 0.6, 0.95, 1 }, time_to_live = 170, speed = 0.4 }
        end
    end
end

local function destroy(o) if o and o.valid then o.destroy() end end

local function aura_off(rec)
    destroy(rec.snow)
    destroy(rec.mist)
    rec.snow, rec.mist = nil, nil
end

local function aura_on(rec)
    local u = rec.unit
    if not rec.snow or not rec.snow.valid then
        rec.snow = rendering.draw_animation { animation = "awe-aquilo-snow", surface = rec.surface, target = { entity = u, offset = { 0, -1.5 } },
            animation_speed = 0.22, x_scale = 1.4, y_scale = 1.4, tint = L.premul({ 0.9, 0.97, 1 }, 0.45), render_layer = "air-object" }
    end
    if rec.mood == "hunt" and (not rec.mist or not rec.mist.valid) then
        rec.mist = rendering.draw_animation { animation = "awe-aquilo-mist", surface = rec.surface, target = { entity = u, offset = { 0, -0.2 } },
            animation_speed = 0.3, x_scale = 1.6, y_scale = 1.6, tint = L.premul({ 0.75, 0.8, 1 }, 0.35), render_layer = "higher-object-under" }
    end
end

local function command(rec, calm)
    local c = rec.unit.commandable
    if calm then
        c.set_command { type = defines.command.go_to_location, destination = rec.target, radius = 3,
            distraction = defines.distraction.by_enemy }
        return
    end
    -- the host picks what is worth smashing (never walls)
    local t = L.host.pick_target(rec.surface, rec.unit.position, 24, "enemy")
    if t then
        c.set_command { type = defines.command.attack, target = t, distraction = defines.distraction.by_anything }
    else
        c.set_command { type = defines.command.attack_area, destination = rec.target, radius = 22,
            distraction = defines.distraction.by_anything }
    end
end

local function emerge(rec, tick)
    local surface = rec.surface
    local name = H.name(rec.tier, false)
    local p0 = { x = rec.wall.x - rec.dir.x * 1.6, y = rec.wall.y - rec.dir.y * 1.6 }
    local pos = surface.find_non_colliding_position(name, p0, 6, 0.5)
    if not pos or not L.host.is_open(surface, pos.x, pos.y) then
        log("AWE aquilo hulk #" .. rec.id .. " found no room to come out")
        L.st().hulks[rec.id] = nil
        return
    end
    local orient = math.atan2(-rec.dir.x, rec.dir.y) / (2 * math.pi)
    local u = surface.create_entity { name = name, position = pos, force = "enemy",
        direction = math.floor(((orient % 1) * 16) + 0.5) % 16 }
    if not u then
        L.st().hulks[rec.id] = nil
        return
    end
    rec.unit, rec.phase, rec.mood, rec.born = u, "out", "calm", tick
    rec.rime_at = { x = pos.x, y = pos.y }
    surface.create_entity { name = "awe-aquilo-hulk-emerge", position = rec.wall }
    command(rec, true)
end

local function set_mood(rec, mood)
    if rec.mood == mood then return end
    rec.mood = mood
    rec.unit = L.swap(rec.unit, H.name(rec.tier, mood == "hunt"))
    aura_off(rec)   -- the old render objects went with the old entity
    if mood == "hunt" then
        L.voice(rec.surface, "glacierhulk", "aggro", rec.unit.position)
        rec.hunt_since = game.tick
        command(rec, false)
    end
end

local function leave(rec, why)
    local u = rec.unit
    if u and u.valid then
        if L.watched(rec.surface, u.position) then rec.surface.create_entity { name = "awe-aquilo-hulk-emerge", position = u.position } end
        u.destroy()
    end
    aura_off(rec)
    log("AWE aquilo hulk #" .. rec.id .. " " .. why)
    L.st().hulks[rec.id] = nil
end

local function rime(rec, pos)
    if L.dist2(pos, rec.rime_at) < 1.2 * 1.2 then return end
    rec.rime_at = { x = pos.x, y = pos.y }
    local n = rec.mood == "hunt" and 2 or 1
    for k = 1, n do
        local r1, r2 = L.roll(rec.seed, game.tick, k), L.roll(rec.seed, game.tick, k + 7)
        rec.surface.create_trivial_smoke { name = rec.mood == "hunt" and "awe-aquilo-rime-2" or "awe-aquilo-rime-1",
            position = { pos.x + (r1 - 0.5) * 1.6, pos.y + (r2 - 0.5) * 1.2 } }
    end
end

local function step_out(rec, tick)
    local u = rec.unit
    if not (u and u.valid) then
        log("AWE aquilo hulk #" .. rec.id .. " died")
        aura_off(rec)
        L.st().hulks[rec.id] = nil
        return
    end
    local pos = u.position
    local c = u.commandable
    if rec.phase == "leaving" then
        if L.dist2(pos, rec.wall) < 3 * 3 or tick > rec.leave_until then return leave(rec, "walked back into the ice") end
        if not c.has_command then
            c.set_command { type = defines.command.go_to_location, destination = rec.wall, radius = 1.5, distraction = defines.distraction.none }
        end
    elseif tick - rec.born > rec.life then
        set_mood(rec, "calm")
        rec.phase, rec.leave_until = "leaving", tick + 60 * 30
        rec.unit.commandable.set_command { type = defines.command.go_to_location, destination = rec.wall, radius = 1.5,
            distraction = defines.distraction.none }
        return
    elseif rec.mood == "calm" then
        if c.distraction_command or u.health < u.max_health * 0.995 or tick - rec.born > rec.calm_ticks
            or L.dist2(pos, rec.target) < 4 * 4 then
            set_mood(rec, "hunt")
        elseif not c.has_command then
            command(rec, true)
        end
    else
        if not c.has_command then
            command(rec, false)
        end
    end
    u = rec.unit
    pos = u.position
    if L.watched(rec.surface, pos) then
        aura_on(rec)
        rime(rec, pos)
    elseif rec.snow then
        aura_off(rec)
    end
end

-- A ground-pound landed at pos (script trigger of the shockwave explosion):
-- machines in the ring frost over and stop for a few seconds.
function H.frost(surface, pos)
    local s = L.st()
    s.pounds = (s.pounds or 0) + 1
    if #s.frozen >= FROZEN_MAX then return end
    local list = surface.find_entities_filtered { position = pos, radius = 5, type = FROST_TYPES, limit = FROST_PER_POUND * 2 }
    local seen = L.watched(surface, pos)
    local n = 0
    for _, e in pairs(list) do
        if n >= FROST_PER_POUND or #s.frozen >= FROZEN_MAX then break end
        local f = e.force.name
        if f ~= "enemy" and f ~= "neutral" and e.valid and not e.disabled_by_script then
            e.disabled_by_script = true
            if e.disabled_by_script then
                n = n + 1
                s.frozen[#s.frozen + 1] = { e = e, thaw = game.tick + FROZEN_TICKS }
                if seen then
                    local box = e.prototype.selection_box
                    local w = math.max(1, box.right_bottom.x - box.left_top.x)
                    rendering.draw_sprite { sprite = "awe-aquilo-frostlock", surface = surface, target = e, time_to_live = FROZEN_TICKS,
                        x_scale = w * 0.6, y_scale = w * 0.6, tint = { 0.85, 0.95, 1, 0.9 }, render_layer = "higher-object-above" }
                end
            end
        end
    end
    if n > 0 then L.wake() end
end

local function thaw(tick, all)
    local s = storage.aquilo
    if not (s and #s.frozen > 0) then return end
    local keep = {}
    for _, r in pairs(s.frozen) do
        if all or tick >= r.thaw then
            if r.e.valid then r.e.disabled_by_script = false end
        else
            keep[#keep + 1] = r
        end
    end
    s.frozen = keep
end

function H.step(tick)
    thaw(tick)
    local s = storage.aquilo
    if not (s and next(s.hulks)) then return end
    for id, rec in pairs(s.hulks) do
        if not rec.surface.valid then
            s.hulks[id] = nil
        elseif rec.phase == "warn" then
            if tick >= rec.warn_until then emerge(rec, tick) end
        else
            step_out(rec, tick)
        end
    end
end

function H.busy()
    local s = storage.aquilo
    return s ~= nil and (next(s.hulks) ~= nil or #s.frozen > 0)
end

function H.count(surface_index)
    local n = 0
    for _, rec in pairs(L.st().hulks) do
        if not surface_index or rec.surface.index == surface_index then n = n + 1 end
    end
    return n
end

function H.stop_all()
    for id, rec in pairs(L.st().hulks) do
        if rec.unit and rec.unit.valid then rec.unit.destroy() end
        aura_off(rec)
        L.st().hulks[id] = nil
    end
    thaw(game.tick, true)
end

function H.info()
    local out = {}
    for id, rec in pairs(L.st().hulks) do
        local u = rec.unit
        local c = u and u.valid and u.commandable
        out[#out + 1] = { id = id, phase = rec.phase, mood = rec.mood, tier = rec.tier, pounds = rec.pounds,
            command = c and c.has_command and c.command and c.command.type or nil, distracted = c and c.distraction_command ~= nil or nil,
            hp = u and u.valid and math.floor(u.health) or nil, x = u and u.valid and u.position.x or nil, y = u and u.valid and u.position.y or nil }
    end
    return out
end

return H
