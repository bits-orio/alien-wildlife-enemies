-- Filming scenes for the Fulgora wildlife, built around a centre `c` (open
-- country next to the player, or a pocket a host carved). Variants:
--   "mimic"      a mimic among scrap heaps beside a small grid behind a wall
--                line: the player wakes it and steps back behind the wall
--   "heaps"      the heaps alone
--   "close", "close_cam", "death"  close-ups of the mimic waking (and dying)
--   "wraith", "wraith_death", "wraith_close"   a wraith over a small grid
--   "swarm"      skitters out of the land at a small base behind a wall
--   "compare"    vanilla enemies beside ours, standing (stills)
--   "fight"      turrets against a mimic, skitters and a wraith
-- Steps of a scene run on 30-tick timers (scripts/creatures/fulgora.lua
-- on_object_destroyed): no tick handler.
local F = require("scripts.creatures.fulgora")
local host = require("scripts.host")
local L = F.L

local demo = {}

local function st() return L.st() end

local KEEP = {}
for _, n in pairs(host.blocking_names()) do KEEP[n] = true end

local function clear_area(surface, c, r)
    for _, e in pairs(surface.find_entities_filtered { position = c, radius = r }) do
        if e.valid and e.type ~= "character" and not KEEP[e.name] then e.destroy() end
    end
end

local function scrap_patch(surface, c, w, h)
    for dx = 0, w - 1 do
        for dy = 0, h - 1 do
            if (dx + dy) % 3 ~= 2 or (dx * 7 + dy * 3) % 5 == 0 then
                surface.create_entity { name = "scrap", position = { c.x + dx + 0.5, c.y + dy + 0.5 }, amount = 600 }
            end
        end
    end
end

local function build(surface, name, pos, extra)
    if not prototypes.entity[name] then return nil end
    local t = { name = name, position = pos, force = "player" }
    for k, v in pairs(extra or {}) do t[k] = v end
    return surface.create_entity(t)
end

local function wall_line(surface, x0, y, len)
    local out = {}
    for i = 0, len - 1 do out[#out + 1] = build(surface, "stone-wall", { x0 + i + 0.5, y + 0.5 }) end
    return out
end

local function schedule(at, step)
    step.at = at
    local d = st().demo
    d.steps = d.steps or {}
    d.steps[#d.steps + 1] = step
end

local function demo_tick(surface, c)
    L.timer(surface, { c.x, c.y - 20 }, 30, { kind = "demo" })
end

function demo.run(player, variant, surface, c)
    variant = variant or "mimic"
    if not L.ENABLED then return "fulgora wildlife needs Space Age" end
    clear_area(surface, c, 16)
    st().demo = { steps = {}, variant = variant, center = c, si = surface.index, player_index = player.index, walls = {} }
    local d = st().demo
    if variant ~= "wraith" and surface.freeze_daytime then surface.freeze_daytime = false; surface.always_day = true end
    player.teleport({ c.x - 6, c.y + 1 }, surface)
    local tick = game.tick
    if variant == "mimic" or variant == "heaps" or variant == "close" or variant == "death" or variant == "close_cam" then
        scrap_patch(surface, { x = c.x - 1, y = c.y - 5 }, 9, 9)
        F.add_heap(surface, { c.x + 5.5, c.y - 2.5 }, 2)
        F.add_heap(surface, { c.x + 6.5, c.y + 3 }, 4)
        F.add_heap(surface, { c.x + 3.5, c.y - 4.5 }, 3)
        F.add_dormant(surface, { c.x + 2, c.y + 1 }, 1, false)
        if player.character then
            local armor = player.character.get_inventory(defines.inventory.character_armor)
            if armor and armor.is_empty() then armor.insert { name = "heavy-armor" } end
        end
        if variant == "close_cam" then
            -- a fixed camera on the heap: a stand-in character walks up,
            -- wakes it, then steps away out of reach
            local bait = surface.create_entity { name = "character", position = { c.x - 6, c.y + 1 }, force = "player" }
            d.bait = bait
            local old = player.character
            player.set_controller { type = defines.controllers.god }
            if old and old.valid then old.destroy() end
            player.teleport({ c.x + 1.5, c.y + 0.5 }, surface)
            schedule(tick + 7 * 60, { kind = "walk", bait = true, x = c.x - 0.5, y = c.y + 1.5 })
            schedule(tick + 11 * 60, { kind = "invuln", bait = true })
            schedule(tick + 11 * 60, { kind = "walk", bait = true, x = c.x - 6, y = c.y + 3 })
        elseif variant == "close" or variant == "death" then
            -- passive close-up (it flickers and creaks), then the player steps
            -- in: it unfolds and strikes; the player steps back out of reach
            player.teleport({ c.x - 5, c.y + 1 }, surface)
            if variant == "death" then
                -- straight to the fight; it dies mid-swing
                schedule(tick + 2 * 60, { kind = "walk", x = c.x - 1, y = c.y + 1.5 })
                schedule(tick + 6 * 60, { kind = "kill" })
                schedule(tick + 6.5 * 60, { kind = "invuln" })
                schedule(tick + 6.5 * 60, { kind = "walk", x = c.x - 4, y = c.y + 3 })
            else
                schedule(tick + 9 * 60, { kind = "walk", x = c.x - 1, y = c.y + 1.5 })
                schedule(tick + 13 * 60, { kind = "invuln" })
                schedule(tick + 13 * 60, { kind = "walk", x = c.x - 6, y = c.y + 4 })
            end
        elseif variant == "mimic" then
            -- attack on buildings next to an intact wall line: the player wakes
            -- it, steps back behind the wall and can't be reached; it goes for
            -- the drill, the poles and the machine, the walls stay whole
            d.walls = wall_line(surface, c.x - 10, c.y - 3, 14)
            build(surface, "electric-energy-interface", { c.x - 9, c.y - 7 })
            build(surface, "medium-electric-pole", { c.x - 6, c.y - 5 })
            build(surface, "medium-electric-pole", { c.x - 1, c.y - 5 })
            build(surface, "assembling-machine-1", { c.x - 3.5, c.y - 6.5 })
            build(surface, "small-lamp", { c.x + 1.5, c.y - 5.5 })
            build(surface, "electric-mining-drill", { c.x + 1.5, c.y - 2.5 }, { direction = defines.direction.south })
            player.teleport({ c.x - 5, c.y + 3 }, surface)
            schedule(tick + 3 * 60, { kind = "walk", x = c.x - 0.5, y = c.y + 2 })
            schedule(tick + 5 * 60, { kind = "invuln" })
            schedule(tick + 5 * 60, { kind = "walk", x = c.x - 3, y = c.y + 0.5 })
        end
    elseif variant == "wraith" or variant == "wraith_death" then
        for i = 0, 4 do build(surface, "medium-electric-pole", { c.x - 8 + i * 5, c.y + 6 }) end
        for i = 0, 5 do build(surface, "small-lamp", { c.x - 8 + i * 3.5, c.y + 4 }) end
        for i = 0, 2 do
            local a = build(surface, "accumulator", { c.x - 4 + i * 3, c.y + 9 })
            if a then a.energy = 5e6 end
        end
        d.walls = wall_line(surface, c.x - 10, c.y + 11, 14)
        build(surface, "lightning-collector", { c.x + 8, c.y + 8 })
        player.teleport({ c.x + 1, c.y + 1 }, surface)
        surface.always_day = false
        surface.freeze_daytime = true
        surface.daytime = 0.46
        -- a strike far from the grid: the wraith drifts calm, then senses the poles
        schedule(tick + 2 * 60, { kind = "strike", x = c.x + 5, y = c.y - 5 })
        if variant == "wraith_death" then schedule(tick + 17 * 60, { kind = "kill", name = L.WRAITH }) end
    elseif variant == "swarm" then
        -- skitters crawl out of the rock face at a small base behind a wall
        d.walls = wall_line(surface, c.x - 8, c.y - 4, 16)
        build(surface, "electric-energy-interface", { c.x - 6, c.y - 7 })
        build(surface, "medium-electric-pole", { c.x - 3, c.y - 6 })
        build(surface, "assembling-machine-1", { c.x, c.y - 7.5 })
        build(surface, "small-lamp", { c.x + 3.5, c.y - 6.5 })
        build(surface, "electric-mining-drill", { c.x + 5.5, c.y - 1.5 })
        build(surface, "transport-belt", { c.x + 2.5, c.y - 0.5 })
        build(surface, "transport-belt", { c.x + 1.5, c.y - 0.5 })
        player.teleport({ c.x - 6, c.y + 6 }, surface)
        schedule(tick + 2 * 60, { kind = "summon", x = c.x + 2, y = c.y + 2 })
    elseif variant == "wraith_close" then
        -- close-up at dusk: an awake wraith over a small grid beside a wall
        -- line: it feeds (tether) and strikes the poles (charge-up, bolts)
        surface.always_day = false
        surface.freeze_daytime = true
        surface.daytime = 0.45
        d.walls = wall_line(surface, c.x - 7, c.y + 4, 12)
        for i = 0, 2 do build(surface, "medium-electric-pole", { c.x - 4 + i * 4, c.y + 2 }) end
        for i = 0, 2 do build(surface, "small-lamp", { c.x - 2 + i * 4, c.y + 2.5 }) end
        for i = 0, 1 do
            local acc = build(surface, "accumulator", { c.x - 3 + i * 5, c.y - 1 })
            if acc then acc.energy = 5e6 end
        end
        player.teleport({ c.x - 1, c.y + 1 }, surface)
        schedule(tick + 60, { kind = "wraith_awake", x = c.x + 3, y = c.y - 3 })
    elseif variant == "compare" then
        -- a still: vanilla enemies next to ours, all standing (neutral force)
        surface.always_day = true
        local row = { { "big-biter", -9 }, { "big-spitter", -6 }, { "medium-strafer-pentapod", -2 }, { L.MIMIC, 3 },
            { L.WRAITH, 7.5 }, { L.SKITTER, 10 }, { L.SKITTER_CALM, 11.5 } }
        for _, r in pairs(row) do
            if prototypes.entity[r[1]] then
                local e = surface.create_entity { name = r[1], position = { c.x + r[2], c.y }, force = "neutral", direction = defines.direction.south }
                if e and e.commandable then L.cmd(e, { type = defines.command.stop, distraction = defines.distraction.none }) end
            end
        end
        F.add_dormant(surface, { c.x + 3, c.y + 4 }, 2, false).disabled_by_script = true
        F.add_heap(surface, { c.x - 1, c.y + 4 }, 2)
        player.teleport({ c.x, c.y + 9 }, surface)
    elseif variant == "fight" then
        for _, p in pairs({ { c.x - 9, c.y - 2 }, { c.x - 9, c.y + 3 } }) do
            local t = build(surface, "gun-turret", p)
            if t then t.insert { name = "piercing-rounds-magazine", count = 50 } end
        end
        build(surface, "electric-energy-interface", { c.x - 12, c.y + 7 })
        build(surface, "medium-electric-pole", { c.x - 10, c.y + 6 })
        build(surface, "laser-turret", { c.x - 8, c.y + 7 })
        d.walls = wall_line(surface, c.x - 6, c.y - 6, 1)
        schedule(tick + 60, { kind = "emerge", x = c.x + 6, y = c.y - 1 })
        schedule(tick + 90, { kind = "skitters", x = c.x + 8, y = c.y + 3, n = 5 })
        schedule(tick + 150, { kind = "wraith", x = c.x + 7, y = c.y + 6 })
    end
    demo_tick(surface, c)
    return c
end

local function run_demo_steps()
    local d = st().demo
    if not d.steps or #d.steps == 0 then return end
    local surface = game.get_surface(d.si)
    if not surface then return end
    local player = d.player_index and game.get_player(d.player_index)
    local tick = game.tick
    local keep = {}
    for _, s in pairs(d.steps) do
        if tick < s.at then
            keep[#keep + 1] = s
        elseif s.kind == "build" then
            local e = build(surface, s.name, { s.x, s.y }, { direction = s.dir })
            if e then surface.play_sound { path = "utility/build_medium", position = e.position } end
        elseif s.kind == "walk" and s.bait then
            if d.bait and d.bait.valid then d.bait.teleport({ s.x, s.y }) end
        elseif s.kind == "walk" and player then
            player.teleport({ s.x, s.y }, surface)
        elseif s.kind == "invuln" and (s.bait and d.bait and d.bait.valid or player and player.character) then
            local ch = s.bait and d.bait or player.character
            ch.destructible = false
            local recs = {}   -- a copy: L.swap() re-keys st().units
            for _, r in pairs(st().units) do recs[#recs + 1] = r end
            for _, r in pairs(recs) do
                if r.e and r.e.valid and r.kind ~= "wraith" then
                    local t = L.nearest_target(r.e.surface, r.e.position)
                    if not L.hunt(r.e, t) then
                        r.state = "settle"
                        local e = r.kind == "mimic" and L.swap(r.e, L.MIMIC_CALM) or r.e
                        L.cmd(e, { type = defines.command.wander, radius = 3, ticks_to_wait = 420 })
                    end
                end
            end
        elseif s.kind == "summon" then
            F.summon(surface, { x = s.x, y = s.y }, 1)
        elseif s.kind == "kill" then
            local m = surface.find_entities_filtered { name = s.name and { s.name, L.WRAITH_CALM } or { L.MIMIC, L.MIMIC_CALM }, position = d.center, radius = 40, limit = 1 }[1]
            if m then m.die(player and player.force or "player", player and player.character) end
        elseif s.kind == "strike" then
            if prototypes.entity["lightning"] then surface.execute_lightning { name = "lightning", position = { s.x, s.y } } end
            F.wraith.spawn(surface, { x = s.x, y = s.y }, true)
        elseif s.kind == "emerge" then
            F.emerge(surface, { x = s.x, y = s.y }, 3, player and player.character)
        elseif s.kind == "skitters" then
            F.spawn_skitters(surface, { x = s.x, y = s.y }, s.n, player and player.character)
        elseif s.kind == "wraith_awake" then
            local u = F.wraith.spawn(surface, { x = s.x, y = s.y }, true, true)
            local r = u and st().units[u.unit_number]
            if r then r.age = 5; r.state = "seek" end
        elseif s.kind == "wraith" then
            F.wraith.spawn(surface, { x = s.x, y = s.y }, true, true)
        end
    end
    d.steps = keep
    if #keep > 0 then demo_tick(surface, d.center) end
end

F.on_demo_timer = run_demo_steps

function demo.stats()
    local s = st()
    local kinds = {}
    for _, r in pairs(s.units) do kinds[r.kind] = (kinds[r.kind] or 0) + 1 end
    local timers = 0
    for _, t in pairs(s.timers) do if t.kind ~= "unit" then timers = timers + 1 end end
    return { units = kinds, timers = timers }
end

-- One creature through the module (tests and filming): "mimic" unfolds from
-- a heap and hunts, "wraith" is born calm, "skitters" n of them.
function demo.spawn(surface, kind, pos, n)
    if kind == "mimic" then
        local d = F.add_dormant(surface, pos, 1, false)
        return d and F.wake(d, L.nearest_target(surface, pos)) ~= nil
    elseif kind == "wraith" then
        return F.wraith.spawn(surface, pos, true) ~= nil
    elseif kind == "skitters" then
        return #F.spawn_skitters(surface, pos, n or 4, L.nearest_target(surface, pos)) > 0
    end
end

return demo
