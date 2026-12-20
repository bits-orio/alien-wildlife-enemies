-- Shard Harrier flights. Harriers come down out of the
-- dark over their target (a column of falling glitter and a shadow
-- on the floor first), glide calm (cyan) for a moment, then turn violet and
-- hunt; they pass over walls, rock and pillars (no collision mask) but
-- turrets shoot them. A leash keeps them over open ground: one that hangs over
-- closed land or void for a few steps is called back to the target, one that strays
-- far leaves. When the flight is over they rise back into the dark.
--
-- Script cost: one step per flight every 30 ticks (the module's keyed tick),
-- a fixed budget of units per step; nothing while no flight is out.
local L = require("scripts.creatures.aquilo_lib")

local R = {}
R.CALM, R.HUNT = "awe-shard-harrier-calm", "awe-shard-harrier"
R.MAX = 10
local ARRIVE_PER_STEP = 2
local BUDGET = 8
local WARN = 60
local CALM_TICKS = 50
local FIGHT_TICKS = 60 * 35
local OFF_STEPS = 3           -- steps over rock or void before it is called back
local STRAY_R2 = 36 * 36

function R.ready() return prototypes.entity[R.HUNT] ~= nil end

local function spots(surface, pos, n, seed)
    local out = {}
    local tries = 0
    local is_open = L.host.open_memo(surface)
    while #out < n and tries < n * 12 do
        tries = tries + 1
        local a = L.roll(seed, tries, 1) * 2 * math.pi
        local d = 2 + L.roll(seed, tries, 2) * 6
        local p = { x = pos.x + math.cos(a) * d, y = pos.y + math.sin(a) * d }
        if is_open(p.x, p.y) and not L.host.sealed(surface, p.x, p.y, "land") then out[#out + 1] = p end
    end
    return out
end

-- Start a flight of `count` harriers coming down over `pos`.
-- opts: delay, fight_ticks, calm_ticks, radius, target (hunt there instead of
-- over pos). Returns the record.
function R.start(surface, pos, count, opts)
    opts = opts or {}
    if not R.ready() then return nil end
    local id = L.new_id()
    local seed = (surface.map_gen_settings.seed + id * 15485863) % 2147483647
    -- the host says where flyers can drop in (open ground under a cave ceiling or the sky)
    local centre = L.host.emerge_point(surface, pos, "ceiling", 0, 6)
    if not centre then return nil end -- nowhere to come down: never on top of the target
    local list = spots(surface, centre, math.min(count, R.MAX), seed)
    if #list == 0 then return nil end
    local tick = game.tick + (opts.delay or 0)
    local rec = {
        id = id, surface = surface, target = opts.target or { x = pos.x, y = pos.y }, units = {}, born = {}, off = {},
        arrivals = {}, phase = "arrive", cursor = 1, seed = seed,
        fight_until = tick + WARN + (opts.fight_ticks or FIGHT_TICKS),
        calm_ticks = opts.calm_ticks or CALM_TICKS, radius = opts.radius or 16,
    }
    for k, p in pairs(list) do
        local at = tick + WARN + math.floor((k - 1) / ARRIVE_PER_STEP) * L.STEP
        rec.arrivals[#rec.arrivals + 1] = { p = p, at = at }
        if L.watched(surface, p) then
            local ttl = at - game.tick + 10
            rendering.draw_animation { animation = "awe-aquilo-column", surface = surface, target = { p.x, p.y - 2.2 }, time_to_live = ttl,
                animation_speed = 0.25, x_scale = 0.8, y_scale = 1.0, tint = L.premul({ 0.85, 0.97, 1 }, 0.9), render_layer = "air-object" }
            rendering.draw_sprite { sprite = "awe-aquilo-shadow", surface = surface, target = { p.x + 0.9, p.y + 0.4 }, time_to_live = ttl,
                x_scale = 1.1, y_scale = 0.6, tint = { 0, 0, 0, 0.5 }, render_layer = "lower-object" }
        end
    end
    L.st().flights[id] = rec
    L.wake()
    L.voice(surface, "shardharrier", "idle", pos)
    log("AWE aquilo harrier flight #" .. id .. " of " .. #list .. " over " .. math.floor(pos.x) .. "," .. math.floor(pos.y))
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

local function arrive(rec, tick)
    local keep = {}
    for _, a in pairs(rec.arrivals) do
        if tick >= a.at then
            local u = rec.surface.create_entity { name = R.CALM, position = a.p, force = "enemy" }
            if u then
                rec.units[#rec.units + 1] = u
                rec.born[u.unit_number] = tick
                rec.surface.create_entity { name = "awe-aquilo-harrier-arrive", position = { a.p.x, a.p.y - 1.6 } }
                -- a calm glide around the target before the dive
                local ang = L.roll(rec.seed, u.unit_number, 5) * 2 * math.pi
                u.commandable.set_command { type = defines.command.go_to_location, radius = 1.5,
                    destination = { x = rec.target.x + math.cos(ang) * 4, y = rec.target.y + math.sin(ang) * 3 },
                    distraction = defines.distraction.none }
            end
        else
            keep[#keep + 1] = a
        end
    end
    rec.arrivals = keep
end

local function rise(rec, u)
    rec.surface.create_entity { name = "awe-aquilo-harrier-leave", position = { u.position.x, u.position.y - 1.6 } }
    u.destroy()
end

local function step(rec, tick)
    if #rec.arrivals > 0 then arrive(rec, tick) end
    if rec.phase == "arrive" and #rec.arrivals == 0 then rec.phase = "fight" end
    local n = L.compact(rec)
    if rec.phase ~= "leave" and tick >= rec.fight_until then rec.phase, rec.cursor = "leave", 1 end
    if rec.phase == "leave" then
        L.each_budget(rec, BUDGET, function(u) rise(rec, u) end)
        n = L.compact(rec)
    else
        rec.finds, rec.misses = 0, 0
        L.each_budget(rec, BUDGET, function(u)
            local un = u.unit_number
            local pos = u.position
            -- leash: not for long over closed land or void, never far away
            if L.dist2(pos, rec.target) > STRAY_R2 then
                rise(rec, u)
                return
            end
            rec.open = rec.open or {}   -- tile answers for this flight's life (storage)
            if L.host.open_cached(rec.open, rec.surface, pos.x, pos.y) then
                rec.off[un] = nil
            else
                rec.off[un] = (rec.off[un] or 0) + 1
                if rec.off[un] >= OFF_STEPS then
                    rec.off[un] = nil
                    u.commandable.set_command { type = defines.command.go_to_location, destination = rec.target, radius = 2,
                        distraction = defines.distraction.none }
                    return
                end
            end
            if u.name == R.CALM then
                local born = rec.born[un] or tick
                if tick - born >= rec.calm_ticks then
                    local h = L.swap(u, R.HUNT)
                    rec.born[h.unit_number] = born
                    hunt(rec, h)
                    return h
                end
            elseif not u.commandable.has_command then
                hunt(rec, u)
            end
        end)
        -- nothing left to wreck: back up into the dark
        if rec.misses >= 2 and rec.phase == "fight" then rec.phase, rec.cursor = "leave", 1 end
    end
    if n == 0 and #rec.arrivals == 0 then
        log("AWE aquilo harrier flight #" .. rec.id .. " over (" .. rec.phase .. ")")
        L.st().flights[rec.id] = nil
    end
end

function R.step(tick)
    local s = storage.aquilo
    if not (s and next(s.flights)) then return end
    for id, rec in pairs(s.flights) do
        if not rec.surface.valid then s.flights[id] = nil else step(rec, tick) end
    end
end

function R.count(surface_index)
    local n = 0
    for _, rec in pairs(L.st().flights) do
        if not surface_index or rec.surface.index == surface_index then n = n + 1 end
    end
    return n
end

function R.units()
    local n = 0
    for _, rec in pairs(L.st().flights) do n = n + #rec.units + #rec.arrivals end
    return n
end

function R.stop_all()
    for id, rec in pairs(L.st().flights) do
        for _, u in pairs(rec.units) do if u.valid then u.destroy() end end
        L.st().flights[id] = nil
    end
end

return R
