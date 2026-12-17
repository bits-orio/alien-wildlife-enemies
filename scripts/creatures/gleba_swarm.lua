-- Mire Skitterer swarms. They pour out of the land (a rock face, or open
-- ground out of sight) in bursts, attack what the player has built nearby,
-- and after a while run back to where they came from and dive in. They are
-- real units: the engine moves them, plays their voices (warcry = aggro,
-- attack, death, idle) and their glow and light; their bites deal
-- awe-wildlife damage.
--
-- Script cost: one step per swarm every 30 ticks, from the module's (keyed,
-- otherwise asleep) tick handler, with a fixed budget of units looked at per
-- step (round robin), whatever the swarm's size. Nothing when no swarm is out.
local crosser = require("scripts.crosser")
local hash = require("scripts.lib.hash")
local walker = require("scripts.creatures.gleba_walker")
local edges = require("scripts.edges")
local host = require("scripts.host")

local swarm = {}

swarm.UNIT = "awe-gleba-skitterer"
swarm.MAD = "awe-gleba-skitterer-mad"   -- they come out mad (round 7: bites x 0.88, +8% speed); calm when they retreat
local S_PICK = 7311
local FIGHT_TICKS = 60 * 40
local RETREAT_TICKS = 60 * 15
local POUR_PER_STEP = 4
local BUDGET = 12              -- units looked at per swarm step

local st = walker.st

local function edge_tiles(surface, p, r) return edges.tiles(surface, p, r) end

-- Start a swarm of `count` critters coming out of the land near `origin`
-- and going for `target`. Returns the swarm or nil when no open ground is near.
function swarm.start(surface, origin, target, count, opts)
    opts = opts or {}
    if not prototypes.entity[swarm.UNIT] then return nil end
    local edges = edge_tiles(surface, origin, 6)
    if #edges == 0 then return nil end
    local s = st()
    local id = s.next_id
    s.next_id = id + 1
    local delay = opts.delay or 0
    local sw = {
        id = id, surface = surface, origin = origin, target = target, edges = edges,
        pending = count, units = {}, phase = "pour", next_spawn = game.tick + delay, cursor = 1,
        fight_until = game.tick + delay + (opts.fight_ticks or FIGHT_TICKS), walker_id = opts.walker_id,
        seed = (surface.map_gen_settings.seed + id * 104729) % 2147483647,
    }
    s.swarms[id] = sw
    if walker.wake then walker.wake() end
    surface.play_sound { path = "awe-skitterer-aggro", position = origin, volume_modifier = 1 }
    log("AWE gleba swarm #" .. id .. " of " .. count .. " from " .. math.floor(origin.x) .. "," .. math.floor(origin.y))
    return sw
end

local function command_attack(sw, u)
    u.commandable.set_command { type = defines.command.attack_area, destination = sw.target, radius = 18,
        distraction = defines.distraction.by_anything }
end

local function pour(sw, tick)
    if tick < sw.next_spawn then return end
    local surface = sw.surface
    for k = 1, math.min(POUR_PER_STEP, sw.pending) do
        local i = math.floor(hash.roll(sw.seed, sw.pending, tick + k, S_PICK) * #sw.edges) + 1
        local e = sw.edges[i]
        sw.pending = sw.pending - 1
        local pos = surface.find_non_colliding_position(swarm.UNIT, e, 2, 0.25)
        sw.open = sw.open or {}   -- tile answers for this swarm's life (storage)
        if pos and host.open_cached(sw.open, surface, pos.x, pos.y) then
            local u = surface.create_entity { name = prototypes.entity[swarm.MAD] and swarm.MAD or swarm.UNIT, position = pos, force = "enemy" }
            if u then
                sw.units[#sw.units + 1] = u
                if walker.watched(surface, pos) then
                    surface.create_entity { name = "awe-gleba-burrow", position = pos }
                end
                command_attack(sw, u)
            end
        end
    end
end

local function nearest_edge(sw, p)
    local best, bd
    for _, e in pairs(sw.edges) do
        local d = (e.x - p.x) ^ 2 + (e.y - p.y) ^ 2
        if not bd or d < bd then best, bd = e, d end
    end
    return best
end

function swarm.retreat(sw, tick)
    if sw.phase == "retreat" then return end
    sw.phase = "retreat"
    sw.pending = 0
    sw.retreat_until = tick + RETREAT_TICKS
    sw.cursor = 1
    sw.sent = {}
end

-- Look at up to BUDGET units, starting where the last step stopped.
local function each_budget(sw, fn)
    local n = #sw.units
    if n == 0 then return end
    local i = sw.cursor
    for _ = 1, math.min(BUDGET, n) do
        if i > n then i = 1 end
        fn(sw.units[i], i)
        i = i + 1
    end
    sw.cursor = i
end

local function compact(sw)
    local live = {}
    for _, u in pairs(sw.units) do
        if u.valid then live[#live + 1] = u end
    end
    sw.units = live
    if sw.cursor > #live then sw.cursor = 1 end
    return #live
end

local function step(sw, tick)
    if sw.phase == "pour" then
        pour(sw, tick)
        if sw.pending <= 0 then sw.phase = "fight" end
    end
    local n = compact(sw)
    if sw.phase ~= "retreat" then
        local w = sw.walker_id and storage.gleba.walkers[sw.walker_id]
        local walker_gone = sw.walker_id and not w
        if tick >= sw.fight_until or (walker_gone and tick >= (sw.gone_at or tick) + 240) then
            swarm.retreat(sw, tick)
        elseif walker_gone and not sw.gone_at then
            sw.gone_at = tick
        elseif sw.phase == "fight" then
            -- idle critters (target destroyed): look for something else nearby
            each_budget(sw, function(u)
                if not u.commandable.has_command then command_attack(sw, u) end
            end)
        end
    end
    if sw.phase == "retreat" then
        local late = tick >= sw.retreat_until
        each_budget(sw, function(u, i)
            local dest = sw.sent[u.unit_number]
            if not dest then
                -- calm again on the way home: the calm twin takes its place
                if u.name == swarm.MAD then
                    local n = u.surface.create_entity { name = swarm.UNIT, position = u.position, force = "enemy" }
                    if n then
                        n.health = u.health
                        u.destroy()
                        sw.units[i] = n
                        u = n
                    end
                end
                dest = nearest_edge(sw, u.position)
                sw.sent[u.unit_number] = dest
                u.commandable.set_command { type = defines.command.go_to_location, destination = dest, radius = 0.8,
                    distraction = defines.distraction.none }
            end
            local p = u.position
            if late or (p.x - dest.x) ^ 2 + (p.y - dest.y) ^ 2 < 2.5 then
                if walker.watched(sw.surface, p) then
                    sw.surface.create_entity { name = "awe-gleba-burrow", position = p }
                end
                sw.sent[u.unit_number] = nil
                u.destroy()
            end
        end)
        n = compact(sw)
    end
    if n == 0 and sw.phase ~= "pour" then
        log("AWE gleba swarm #" .. sw.id .. " over (" .. sw.phase .. ")")
        st().swarms[sw.id] = nil
    end
end

function swarm.step(tick)
    local s = storage.gleba
    if not (s and next(s.swarms)) then return end
    for id, sw in pairs(s.swarms) do
        if not sw.surface.valid then s.swarms[id] = nil else step(sw, tick) end
    end
end

function swarm.count(surface_index)
    local n = 0
    for _, sw in pairs(st().swarms) do
        if not surface_index or sw.surface.index == surface_index then n = n + 1 end
    end
    return n
end

function swarm.stop_all()
    for id, sw in pairs(st().swarms) do
        for _, u in pairs(sw.units) do if u.valid then u.destroy() end end
        st().swarms[id] = nil
    end
end

return swarm
