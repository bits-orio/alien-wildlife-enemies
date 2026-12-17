-- The Mire Stalker's crossing.
--
-- The stalker is a spider-unit (prototypes/gleba.lua): the engine walks
-- it, plants its feet, fires its footfall and stomp effects, attacks, plays
-- its voices, drops its loot and dies. This file only does what the engine
-- cannot:
--   1. warning: a pulsing glow in the land where it will come out, a
--      dashed track, a distant call (render objects with a time to live, so
--      nothing is updated per tick);
--   2. emergence: the unit is created just inside the open span in a burst
--      of rock, mud and spores, and sent along waypoints of the planned track
--      (scripts/crosser_plan.lua) with distraction by_enemy: it turns on
--      turrets and players in reach and tramples what stands under its feet;
--   3. exit: near the far side it dives back into the land (a burst, then
--      the unit is removed); a stalker that has lost its way does the same
--      after a while;
--   4. aggression light: while it fights, a magenta light rides on it (one
--      render object made and destroyed on the change, nothing per tick);
--   5. calm spore puffs from its crown, only while a player is near.
-- All of it runs from one 30-tick step that returns before any API call
-- when no stalker is out or warning.
local crosser = require("scripts.crosser")
local hash = require("scripts.lib.hash")

local walker = {}

walker.UNITS = { "awe-gleba-stalker-1", "awe-gleba-stalker-2", "awe-gleba-stalker-3" }
-- the mad twins (round 7): attack x 0.88, legs 8% quicker, hotter flickering crown
walker.MAD = { "awe-gleba-stalker-1-mad", "awe-gleba-stalker-2-mad", "awe-gleba-stalker-3-mad" }
local MAD_HOLD = 60 * 10    -- stays mad this long after its last fight (no flapping)
walker.STEP = 30
local WAYPOINT_EVERY = 7       -- tiles along the track
local MAX_LIFE = 60 * 120      -- a stalker that has not left by then dives into the floor
local HUNT_MAX = 60 * 15       -- longest fight before it loses interest
local CALM = 60 * 10           -- then it walks on undistracted this long
local WATCH_R2 = 48 * 48       -- "a screen" from a connected player
local PLAN_SPEC = { min_span = 16, max_span = 50, wiggle = { amp = 0.6, wave = 18 }, bow = 2 }
local EDGE_IN, EDGE_OUT = 4, 5.5   -- it comes out this far inside the entry, and leaves this far before the far side
local BODY_LEN = 3
local S_FX = 7301

walker.TUNING = { warn_ticks = 180 }

local function st()
    storage.gleba = storage.gleba or { next_id = 1, walkers = {}, swarms = {} }
    return storage.gleba
end
walker.st = st

local function destroy(o) if o and o.valid then o.destroy() end end
local function premul(r, g, b, a) return { r = r * a, g = g * a, b = b * a, a = a } end

local function sound(surface, path, pos, vol)
    if helpers.is_valid_sound_path(path) then
        surface.play_sound { path = path, position = pos, volume_modifier = vol or 1 }
    end
end
walker.sound = sound

-- Is any connected player within about a screen of `pos`?
local function watched(surface, pos)
    for _, p in pairs(game.connected_players) do
        if p.surface == surface then
            local q = p.position
            if (q.x - pos.x) ^ 2 + (q.y - pos.y) ^ 2 < WATCH_R2 then return true end
        end
    end
    return false
end
walker.watched = watched

local function point(plan, s)
    local i = math.max(1, math.min(plan.n, math.floor(s / 0.5) + 1))
    return { x = plan.px[i], y = plan.py[i] }
end

-- Plan a crossing near `position` and start its warning; returns the record.
-- opts: orientation, strict, salt (as crosser.plan), warn_ticks.
function walker.start(surface, position, intensity, opts)
    opts = opts or {}
    intensity = math.max(1, math.min(3, intensity or 1))
    if not prototypes.entity[walker.UNITS[intensity]] then return nil end
    local plan = crosser.plan(surface, position, opts, BODY_LEN, PLAN_SPEC)
    if not plan then return nil end
    local s = st()
    local id = s.next_id
    s.next_id = id + 1
    local span = plan.exit_s - plan.entry_s
    local wps = {}
    local d = math.min(WAYPOINT_EVERY, span / 3)
    local at = plan.entry_s + EDGE_IN + d
    while at < plan.exit_s - EDGE_OUT do
        wps[#wps + 1] = point(plan, at)
        at = at + d
    end
    wps[#wps + 1] = point(plan, plan.exit_s - EDGE_OUT + 0.5)
    local warn = opts.warn_ticks or walker.TUNING.warn_ticks
    local w = {
        id = id, surface = surface, intensity = intensity,
        entry = plan.entry, exit = point(plan, plan.exit_s - EDGE_OUT + 0.5), spawn = point(plan, plan.entry_s + EDGE_IN), wps = wps,
        orientation = plan.orientation,
        phase = "warn", t0 = game.tick, warn_until = game.tick + warn,
        seed = (surface.map_gen_settings.seed + id * 7919) % 2147483647,
    }
    s.walkers[id] = w
    if walker.wake then walker.wake() end
    walker.warn(w, warn)
    log("AWE gleba stalker #" .. id .. " entry " .. math.floor(w.entry.x) .. "," .. math.floor(w.entry.y)
        .. " exit " .. math.floor(w.exit.x) .. "," .. math.floor(w.exit.y) .. " span " .. span .. " waypoints " .. #wps)
    return w
end

-- The warning: drawn once, every object lives exactly as long as the warning.
function walker.warn(w, ttl)
    local surface = w.surface
    surface.play_sound { path = "awe-stalker-tell", position = w.entry, volume_modifier = 1 }   -- the boss tell
    if not watched(surface, w.entry) then return end
    if helpers.is_valid_animation_path("awe-gleba-pulse") then
        rendering.draw_animation { animation = "awe-gleba-pulse", surface = surface, target = w.entry, time_to_live = ttl,
            animation_speed = 0.12, x_scale = 3, y_scale = 3, tint = premul(0.25, 1, 0.8, 0.8), render_layer = "light-effect", light_mode = "glow" }
    end
    rendering.draw_light { sprite = "utility/light_medium", surface = surface, target = w.entry, time_to_live = ttl,
        scale = 2.5, intensity = 0.6, color = { 0.25, 1, 0.8 } }
    local x1, y1 = w.entry.x, w.entry.y
    for _, p in pairs(w.wps) do
        if (p.x - w.entry.x) ^ 2 + (p.y - w.entry.y) ^ 2 > 16 * 16 then break end
        rendering.draw_line { surface = surface, from = { x1, y1 }, to = { p.x, p.y }, time_to_live = ttl,
            color = premul(0.3, 1, 0.7, 0.45), width = 3, dash_length = 0.45, gap_length = 0.4, render_layer = "decals" }
        x1, y1 = p.x, p.y
    end
    for k = 1, 4 do
        local r1 = hash.roll(w.seed, k, 1, S_FX) - 0.5
        surface.create_trivial_smoke { name = "awe-gleba-spore-teal", position = { w.entry.x + r1 * 2, w.entry.y + (hash.roll(w.seed, k, 2, S_FX) - 0.5) * 2 } }
    end
    for _, player in pairs(game.connected_players) do
        if player.surface == surface and (player.position.x - w.entry.x) ^ 2 + (player.position.y - w.entry.y) ^ 2 < 70 * 70 then
            player.create_local_flying_text { text = "Something huge stirs in the mire...", position = { w.entry.x, w.entry.y - 1.5 },
                color = { 0.4, 1, 0.7 }, time_to_live = 160, speed = 0.4 }
        end
    end
end

local function dist2(a, b) return (a.x - b.x) ^ 2 + (a.y - b.y) ^ 2 end

local function command(w, from, calm)
    local dist = calm and defines.distraction.none or defines.distraction.by_enemy
    local cmds = {}
    for i = from, #w.wps do
        cmds[#cmds + 1] = { type = defines.command.go_to_location, destination = w.wps[i], radius = 2, distraction = dist }
    end
    if #cmds == 0 then return end
    w.unit.commandable.set_command { type = defines.command.compound, structure_type = defines.compound_command.return_last,
        commands = cmds, distraction = dist }
    w.wp = from
end

local function nearest_wp(w, pos)
    local best, bd = #w.wps, nil
    for i = w.wp or 1, #w.wps do
        local d = dist2(pos, w.wps[i])
        if not bd or d < bd then best, bd = i, d end
    end
    return best
end

local function emerge(w, tick)
    local surface = w.surface
    local pos = w.spawn
    local u = surface.create_entity { name = walker.UNITS[w.intensity], position = pos, force = "enemy",
        direction = defines.direction.north }
    if not u then
        log("AWE gleba stalker #" .. w.id .. " could not be created")
        st().walkers[w.id] = nil
        return
    end
    w.unit = u
    w.unit_number = u.unit_number
    w.phase = "out"
    w.born = tick
    w.next_puff = tick + 90
    -- it bursts out of the land: rock and mud at the entry, a spore cloud where it stands
    surface.create_entity { name = "awe-gleba-emerge", position = w.entry }
    surface.create_entity { name = "awe-gleba-emerge", position = pos }
    command(w, 1)
    if walker.on_emerge then walker.on_emerge(w) end
end

local function leave(w, why)
    local u = w.unit
    if u and u.valid then
        u.surface.create_entity { name = "awe-gleba-burrow", position = u.position }
        u.destroy()
    end
    destroy(w.light)
    log("AWE gleba stalker #" .. w.id .. " " .. why)
    st().walkers[w.id] = nil
    if walker.on_finish then walker.on_finish(w) end
end

-- calm <-> mad: the twin takes the unit's place (same health), resumes the crossing
local function swap(w, mad, tick)
    local u = w.unit
    local n = u.surface.create_entity { name = (mad and walker.MAD or walker.UNITS)[w.intensity], position = u.position,
        force = "enemy", direction = u.direction }
    if not n then return end
    n.health = u.health
    destroy(w.light)
    w.light, w.hunting = nil, false
    u.destroy()
    w.unit, w.unit_number, w.mad = n, n.unit_number, mad
    command(w, nearest_wp(w, n.position))
end

local function step_out(w, tick)
    local u = w.unit
    if not (u and u.valid) then
        -- the engine killed it (dying explosion, corpse and loot are prototype-side)
        log("AWE gleba stalker #" .. w.id .. " died")
        st().walkers[w.id] = nil
        if walker.on_death then walker.on_death(w) end
        return
    end
    local pos = u.position
    if dist2(pos, w.exit) < 2.5 * 2.5 then return leave(w, "walked back into the land") end
    if tick - w.born > MAX_LIFE then return leave(w, "dived into the floor (timeout)") end
    local c = u.commandable
    local hunting = c.distraction_command ~= nil
    -- round 7: mad while it fights and MAD_HOLD after; the twin swaps in on the change
    if hunting then w.mad_until = tick + MAD_HOLD end
    local want_mad = w.mad_until ~= nil and tick < w.mad_until
    if want_mad ~= (w.mad or false) then
        swap(w, want_mad, tick)
        u = w.unit
        if not (u and u.valid) then return end
        c = u.commandable
        hunting = want_mad
        if hunting then
            -- the twin picks the fight up again by itself (distraction by_enemy)
            w.hunt_since = w.hunt_since or tick
        end
    end
    if hunting then
        -- a fight that goes nowhere (a target it cannot reach or kill): it
        -- loses interest and walks on, deaf to distractions for a while
        w.hunt_since = w.hunt_since or tick
        if tick - w.hunt_since > HUNT_MAX then
            command(w, nearest_wp(w, pos), true)
            w.calm_until = tick + CALM
            w.hunt_since = nil
            hunting = false
        end
    else
        w.hunt_since = nil
        if w.calm_until and tick >= w.calm_until then
            w.calm_until = nil
            command(w, nearest_wp(w, pos))
        elseif not c.has_command then
            -- lost its orders (target dead, path failed): resume from the nearest waypoint ahead
            command(w, nearest_wp(w, pos))
        end
    end
    local seen = watched(w.surface, pos)
    if hunting ~= (w.hunting or false) then
        w.hunting = hunting
        destroy(w.light)
        w.light = nil
        if hunting and seen then
            w.light = rendering.draw_light { sprite = "utility/light_medium", surface = w.surface, target = { entity = u, offset = { 0, -1.6 } },
                scale = 4, intensity = 0.75, color = { 1, 0.3, 0.7 } }
        end
    end
    if seen and not hunting and tick >= w.next_puff then
        w.next_puff = tick + 120 + math.floor(hash.roll(w.seed, tick, 3, S_FX) * 150)
        local r = hash.roll(w.seed, tick, 4, S_FX) - 0.5
        w.surface.create_trivial_smoke { name = "awe-gleba-spore-teal", position = { pos.x + r * 0.8, pos.y - 2.4 } }
    end
end

-- One step for every stalker (from the module's 30-tick handler).
function walker.step(tick)
    local s = storage.gleba
    if not (s and next(s.walkers)) then return end
    for id, w in pairs(s.walkers) do
        if not w.surface.valid then
            s.walkers[id] = nil
        elseif w.phase == "warn" then
            if tick >= w.warn_until then emerge(w, tick) end
        else
            step_out(w, tick)
        end
    end
end

function walker.count(surface_index)
    local n = 0
    for _, w in pairs(st().walkers) do
        if not surface_index or w.surface.index == surface_index then n = n + 1 end
    end
    return n
end

function walker.stop_all()
    for id, w in pairs(st().walkers) do
        if w.unit and w.unit.valid then w.unit.destroy() end
        destroy(w.light)
        st().walkers[id] = nil
    end
end

function walker.position(w)
    if w.unit and w.unit.valid then return w.unit.position end
    return w.spawn
end

return walker
