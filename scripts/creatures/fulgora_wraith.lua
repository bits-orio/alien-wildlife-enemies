-- The Arc Wraith, Fulgora's flyer: born where lightning strikes (when a
-- host asks for storm-born wraiths, host rules storm_wraiths) or summoned,
-- drawn to power: it drains accumulators and machines, strikes the grid
-- (the arc jumps on up to three times by script, never to a wall or a
-- person: engine chain triggers ignore target masks), and divides when it
-- has drunk enough. Calm and aggressive looks are two prototypes swapped at
-- state changes. Driven by its own command completions
-- (scripts/creatures/fulgora.lua dispatches them): no tick handler.
local L = require("scripts.creatures.fulgora_lib")
local hash = require("scripts.lib.hash")
local host = require("scripts.host")

local W = {}

local S_STORM = 703
local SEEK_R, FEED_R = 40, 7
local DRAIN_ACC, DRAIN_MACHINE, DRAIN_MAX = 0.9e6, 0.6, 6
local SPLIT_AT, WRAITH_CAP, CAP_R = 60e6, 6, 64
W.CAP = WRAITH_CAP
local POWER_TYPES = { "electric-pole", "accumulator", "lightning-attractor" }
local DRAIN_TYPES = { "accumulator", "lamp", "assembling-machine", "furnace", "mining-drill", "lab", "inserter",
    "radar", "electric-turret", "roboport", "beacon", "lightning-attractor" }
local METAL_TYPES = { "electric-pole", "accumulator", "wall", "gate", "lamp", "simple-entity", "container", "mining-drill" }

function W.count(surface, pos)
    return surface.count_entities_filtered { name = { L.WRAITH, L.WRAITH_CALM }, position = pos, radius = CAP_R }
end

function W.spawn(surface, pos, born, aggressive)
    local p = surface.find_non_colliding_position(L.WRAITH, pos, 6, 0.5)
    if not p then return nil end
    local u = surface.create_entity { name = aggressive and L.WRAITH or L.WRAITH_CALM, position = p, force = "enemy" }
    if not u then return nil end
    L.track(u, "wraith", "drift")
    L.cmd(u, { type = defines.command.wander, radius = 4, ticks_to_wait = 120 })
    if born then surface.play_sound { path = "awe-wraith-born", position = p } end
    return u
end

function W.on_storm(surface, pos, chance)
    if not L.ENABLED or not host.is_region(surface, pos.x, pos.y, "fulgora") then return false end
    if host.sealed(surface, pos.x, pos.y, "rise") then return false end -- lightning on sealed floor births nothing
    local r = hash.roll(L.seed_of(surface), math.floor(pos.x), math.floor(pos.y), S_STORM + game.tick % 1009)
    if r >= (chance or storage.fulgora_storm_chance or 0.25) then return false end
    if W.count(surface, pos) >= WRAITH_CAP then return false end
    return W.spawn(surface, pos, true) ~= nil
end

local function players_power(list)
    local out = {}
    for _, e in pairs(list) do
        local f = e.force.name
        if f ~= "enemy" and f ~= "neutral" then out[#out + 1] = e end
    end
    return out
end

local function lick(surface, from, to)
    surface.create_entity { name = "awe-arc-lick", position = from.position, source = from, target = to,
        source_offset = { 0, -2.15 }, duration = 18 }
end

-- The drain tether: one beam per drained machine per feed cycle (90 ticks),
-- lasting a little longer than the cycle so it reads as continuous while the
-- wraith feeds; drawn only when a player is near enough to see it.
local function tether(surface, from, to)
    surface.create_entity { name = "awe-wraith-tether", position = from.position, source = from, target = to, duration = 105 }
end

-- The chain: after the wraith's own bolt lands (a 30-tick timer, the attack's
-- warm-up), the arc jumps on up to 3 times, machine to pole to machine, never
-- to a wall or a person. One timer and at most 3 bolts per strike cycle.
local CHAIN_TYPES = {}
for _, t in pairs(POWER_TYPES) do CHAIN_TYPES[#CHAIN_TYPES + 1] = t end
for _, t in pairs(DRAIN_TYPES) do CHAIN_TYPES[#CHAIN_TYPES + 1] = t end
local function chain_from(first)
    if not (first and first.valid) then return end
    local surface = first.surface
    local cur, seen = first, { [first.unit_number or 0] = true }
    for _ = 1, 3 do
        local best, bd
        for _, e in pairs(players_power(surface.find_entities_filtered { position = cur.position, radius = 6, type = CHAIN_TYPES, limit = 10 })) do
            if e.valid and not seen[e.unit_number or 0] then
                local d = (e.position.x - cur.position.x) ^ 2 + (e.position.y - cur.position.y) ^ 2
                if not bd or d < bd then best, bd = e, d end
            end
        end
        if not best then return end
        seen[best.unit_number or 0] = true
        surface.create_entity { name = "awe-wraith-beam-bounce", position = cur.position, source = cur, target = best, duration = 36 }
        cur = best
    end
end

local function drain(u, rec)
    local list = players_power(u.surface.find_entities_filtered { position = u.position, radius = FEED_R, type = DRAIN_TYPES, limit = DRAIN_MAX })
    local drained, shown = 0, 0
    local seen = L.watched(u.surface, u.position)
    for _, e in pairs(list) do
        local en = e.energy
        if en and en > 0 then
            local take = e.type == "accumulator" and math.min(en, DRAIN_ACC) or math.min(en * DRAIN_MACHINE, DRAIN_ACC)
            e.energy = en - take
            drained = drained + take
            if seen and shown < 2 then tether(u.surface, e, u); shown = shown + 1 end
        end
    end
    if drained > 0 then
        rec.fed = rec.fed + drained
        u.health = u.health + drained / 1e6 * 8
        if seen then u.surface.play_sound { path = "awe-wraith-drain", position = u.position, volume_modifier = 0.6 } end
    end
    return drained
end

function W.step(u, rec, result)
    local surface, pos = u.surface, u.position
    -- newborns drift dazed for a few cycles before they sense the grid
    rec.age = (rec.age or 0) + 1
    local near
    if rec.age > 4 then
        local power = players_power(surface.find_entities_filtered { position = pos, radius = SEEK_R, type = POWER_TYPES, limit = 12 })
        near = #power > 0 and surface.get_closest(pos, power) or nil
    end
    -- a wraith summoned as a flyer goes back up into
    -- the dark once its time is up and nothing is left to feed on
    -- (or a minute later regardless), so raids end and caps free up.
    if rec.leave_at and game.tick >= rec.leave_at and (not near or game.tick >= rec.leave_at + 3600) then
        surface.play_sound { path = "awe-wraith-born", position = pos }
        u.destroy()
        return
    end
    if not near then
        if rec.state ~= "drift" then
            rec.state = "drift"
            u = L.swap(u, L.WRAITH_CALM)
        end
        -- calm: a thin harmless arc licks out to nearby metal now and then
        rec.cycle = rec.cycle + 1
        if rec.cycle % 3 == 0 and L.watched(surface, pos) then
            local m = surface.find_entities_filtered { position = pos, radius = 5, type = METAL_TYPES, limit = 4 }
            if #m > 0 then lick(surface, u, m[1 + rec.cycle % #m]) end
        end
        if rec.cycle % 4 == 0 then L.voice(surface, "wraith", "idle", pos) end
        L.cmd(u, { type = defines.command.wander, radius = rec.age > 4 and 8 or 3, ticks_to_wait = 150 })
        return
    end
    local d2 = (near.position.x - pos.x) ^ 2 + (near.position.y - pos.y) ^ 2
    if rec.state == "drift" then
        u = L.swap(u, L.WRAITH)
        L.voice(surface, "wraith", "aggro", pos)
    end
    if d2 > FEED_R * FEED_R then
        rec.state = "seek"
        L.cmd(u, { type = defines.command.go_to_location, destination = near.position, radius = 3 })
        return
    end
    rec.state = "feed"
    rec.cycle = rec.cycle + 1
    drain(u, rec)
    if rec.fed >= SPLIT_AT then
        rec.fed = 0
        if W.count(surface, pos) < WRAITH_CAP then
            W.spawn(surface, { x = pos.x + 1, y = pos.y + 1 }, false, true)
        end
    end
    if rec.cycle % 3 == 0 then
        -- strike the grid itself: the engine chains the arcs pole to machine
        L.cmd(u, { type = defines.command.attack, target = near })
        L.timer(surface, near.position, 30, { kind = "chain", first = near })
    else
        L.cmd(u, { type = defines.command.wander, radius = 2, ticks_to_wait = 90 })
    end
end

W.chain_from = chain_from
return W
