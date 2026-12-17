-- Rime Crawler waves. The crawlers swarm out of the land nearest the target
-- in bursts, calm (cyan) for a breath where they came out, then turn violet
-- and hunt; after a while they turn calm again, run back to where they came
-- from and dive in. Real units: the engine moves
-- them, bites (awe-wildlife damage and the chill sticker), plays their voices,
-- glow and light, shatters them and leaves their corpses.
--
-- Script cost: one step per wave every 30 ticks (from the module's keyed
-- tick, asleep while nothing is out), with a fixed budget of units looked at
-- per step, round robin, whatever the wave's size.
local L = require("scripts.creatures.aquilo_lib")

local W = {}
W.CALM, W.HUNT = "awe-rime-crawler-calm", "awe-rime-crawler"
W.MAX = 30                 -- most crawlers one wave brings
local POUR_PER_STEP = 4
local BUDGET = 12
local FIGHT_TICKS = 60 * 40
local RETREAT_TICKS = 60 * 15
local CALM_TICKS = 75      -- a breath at the wall before they turn and hunt

function W.ready() return prototypes.entity[W.HUNT] ~= nil end

-- Start a wave of `count` crawlers out of the land near `origin`, going for
-- `target`. opts: delay, fight_ticks, calm_ticks, radius. Returns the record.
function W.start(surface, origin, target, count, opts)
    opts = opts or {}
    if not W.ready() then return nil end
    local edges = L.edge_tiles(surface, origin, 6)
    if #edges == 0 then return nil end
    local id = L.new_id()
    local delay = opts.delay or 0
    local rec = {
        id = id, surface = surface, origin = origin, target = target, edges = edges,
        pending = math.min(count, W.MAX), units = {}, born = {}, phase = "pour", cursor = 1,
        next_spawn = game.tick + delay, fight_until = game.tick + delay + (opts.fight_ticks or FIGHT_TICKS),
        calm_ticks = opts.calm_ticks or CALM_TICKS, radius = opts.radius or 18,
        seed = (surface.map_gen_settings.seed + id * 104729) % 2147483647,
    }
    L.st().waves[id] = rec
    L.wake()
    L.voice(surface, "rimecrawler", "aggro", origin)
    log("AWE aquilo crawler wave #" .. id .. " of " .. rec.pending .. " from " .. math.floor(origin.x) .. "," .. math.floor(origin.y))
    return rec
end

-- Hunt: the host's pick of a target near the unit (never walls),
-- else whatever the engine finds around the wave's target.
-- At most FINDS target searches per step (a fixed budget); a search that
-- finds nothing counts as a miss: with nothing left to wreck the group goes.
local FINDS = 3
local function hunt(rec, u)
    local t
    if (rec.finds or 0) < FINDS then
        rec.finds = (rec.finds or 0) + 1
        -- nearest to the unit first, else anything around the group's target
        t = L.host.pick_target(rec.surface, u.position, 10, "enemy")
            or L.host.pick_target(rec.surface, rec.target, rec.radius, "enemy")
        if not t then rec.misses = (rec.misses or 0) + 1 end
    end
    if t then
        u.commandable.set_command { type = defines.command.attack, target = t, distraction = defines.distraction.by_anything }
    else
        u.commandable.set_command { type = defines.command.attack_area, destination = rec.target, radius = rec.radius,
            distraction = defines.distraction.by_anything }
    end
end

local function pour(rec, tick)
    if tick < rec.next_spawn then return end
    local surface = rec.surface
    for k = 1, math.min(POUR_PER_STEP, rec.pending) do
        local i = math.floor(L.roll(rec.seed, rec.pending, tick + k) * #rec.edges) + 1
        local e = rec.edges[i]
        rec.pending = rec.pending - 1
        local pos = surface.find_non_colliding_position(W.CALM, e, 2, 0.25)
        rec.open = rec.open or {}   -- tile answers for this wave's life (storage)
        if pos and L.host.open_cached(rec.open, surface, pos.x, pos.y) then
            local u = surface.create_entity { name = W.CALM, position = pos, force = "enemy" }
            if u then
                rec.units[#rec.units + 1] = u
                rec.born[u.unit_number] = tick
                if L.watched(surface, pos) then surface.create_entity { name = "awe-aquilo-crawler-burrow", position = pos } end
                -- creep a few tiles out, wary, before the hunt
                local t = rec.target
                u.commandable.set_command { type = defines.command.go_to_location, radius = 1.5,
                    destination = { x = pos.x + (t.x - pos.x) * 0.2, y = pos.y + (t.y - pos.y) * 0.2 },
                    distraction = defines.distraction.none }
            end
        end
    end
end

function W.retreat(rec, tick)
    if rec.phase == "retreat" then return end
    rec.phase, rec.pending = "retreat", 0
    rec.retreat_until = tick + RETREAT_TICKS
    rec.cursor, rec.sent = 1, {}
end

local function step(rec, tick)
    if rec.phase == "pour" then
        pour(rec, tick)
        if rec.pending <= 0 then rec.phase = "fight" end
    end
    local n = L.compact(rec)
    if rec.phase ~= "retreat" and tick >= rec.fight_until then W.retreat(rec, tick) end
    rec.finds, rec.misses = 0, 0
    if rec.phase ~= "retreat" then
        L.each_budget(rec, BUDGET, function(u)
            if u.name == W.CALM then
                local born = rec.born[u.unit_number] or tick
                if tick - born >= rec.calm_ticks then
                    local h = L.swap(u, W.HUNT)
                    rec.born[h.unit_number] = born
                    hunt(rec, h)
                    return h
                end
            elseif not u.commandable.has_command then
                hunt(rec, u)   -- its target is gone: the next thing nearby
            end
        end)
        if rec.misses >= 2 and rec.phase == "fight" then W.retreat(rec, tick) end
    else
        local late = tick >= rec.retreat_until
        L.each_budget(rec, BUDGET, function(u)
            local dest = rec.sent[u.unit_number]
            if not dest then
                local c = L.swap(u, W.CALM)
                dest = L.nearest(rec.edges, c.position)
                rec.sent[c.unit_number] = dest
                c.commandable.set_command { type = defines.command.go_to_location, destination = dest, radius = 0.8,
                    distraction = defines.distraction.none }
                return c
            end
            if late or L.dist2(u.position, dest) < 2.5 then
                if L.watched(rec.surface, u.position) then
                    rec.surface.create_entity { name = "awe-aquilo-crawler-burrow", position = u.position }
                end
                rec.sent[u.unit_number] = nil
                u.destroy()
            end
        end)
        n = L.compact(rec)
    end
    if n == 0 and rec.phase ~= "pour" then
        log("AWE aquilo crawler wave #" .. rec.id .. " over (" .. rec.phase .. ")")
        L.st().waves[rec.id] = nil
    end
end

function W.step(tick)
    local s = storage.aquilo
    if not (s and next(s.waves)) then return end
    for id, rec in pairs(s.waves) do
        if not rec.surface.valid then s.waves[id] = nil else step(rec, tick) end
    end
end

function W.count(surface_index)
    local n = 0
    for _, rec in pairs(L.st().waves) do
        if not surface_index or rec.surface.index == surface_index then n = n + 1 end
    end
    return n
end

function W.units()
    local n = 0
    for _, rec in pairs(L.st().waves) do n = n + #rec.units + rec.pending end
    return n
end

function W.stop_all()
    for id, rec in pairs(L.st().waves) do
        for _, u in pairs(rec.units) do if u.valid then u.destroy() end end
        L.st().waves[id] = nil
    end
end

return W
