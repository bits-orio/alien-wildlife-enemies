-- Fulgora's wildlife (design: the fulgora media folder's v3/design.md).
--   Scrap Mimic: a dormant mimic is an enemy turret (prototypes/fulgora.lua):
--     the engine unfolds it when something comes close, and its first strike
--     fires the "awe-mimic-wake" script trigger, which swaps it for the
--     walking unit. With nothing left to hunt it settles and folds back into
--     a heap. Dying, it bursts into skitters. With a host that has blocking
--     entities (rock faces), opening one in the Fulgora region can uncover a
--     scrap heap or a dormant mimic.
--   Scrap Skitter: swarm unit (mimic deaths, wave summons); calm when there
--     is nothing to hunt, then burrows away.
--   Arc Wraith: scripts/creatures/fulgora_wraith.lua.
--
-- CPU: no per-tick or nth-tick handler at all. Everything runs on events:
--   on_ai_command_completed (units' commands end after a bounded wait),
--   on_script_trigger_effect (wake, lightning), on_object_destroyed (timers:
--   arming, refold, demo steps), on_entity_died (bursts), uncovering digs.
-- With nothing awake the module costs nothing; one awake creature costs one
-- event every 1.5 to 10 s.
--
--   fulgora.summon(surface, position, intensity) -> bool
--   (filming scenes: scripts/scenes/demo_fulgora.lua)
local L = require("scripts.creatures.fulgora_lib")
local wraith = require("scripts.creatures.fulgora_wraith")
local hash = require("scripts.lib.hash")
local host = require("scripts.host")

local fulgora = {}

local function is_fulgora(surface, x, y) return host.is_region(surface, x, y, "fulgora") end

-- Hash streams (unique across modules): 700-719.
local S_HEAP, S_VAR, S_BURST, S_SPOT = 700, 701, 702, 704
local CHANCE = { scrap = { mimic = 0.035, heap = 0.07 }, floor = { mimic = 0.006, heap = 0.012 } }
local DORMANT_DIRS = { 1, 7, 9, 15 }   -- 16-way directions the heap variants face (long side across the screen)

-- ── scrap mimic ────────────────────────────────────────────────────────────
local function add_dormant(surface, pos, v, arm)
    local e = surface.create_entity { name = L.DORMANT[v], position = pos, force = "enemy" }
    if e and arm then
        -- the dig that uncovered it stands right next to it: arm in 8 s
        e.disabled_by_script = true
        L.timer(surface, pos, 480, { kind = "arm", entity = e })
    end
    return e
end

local function add_heap(surface, pos, v)
    local e = surface.create_entity { name = L.HEAP, position = pos, force = "neutral" }
    if e then e.graphics_variation = v end
    return e
end

-- Uncovering ground under a host's blocking entity (mining a rock face open)
-- can leave a scrap heap; some heaps are dormant mimics. The roll comes
-- first, the region question (maybe a remote call) only for the few hits.
local function on_uncover(event)
    local e = event.entity
    if not (e and e.valid) then return end
    local surface, pos = e.surface, e.position
    local x, y = math.floor(pos.x), math.floor(pos.y)
    local seed = L.seed_of(surface)
    local r = hash.roll(seed, x, y, S_HEAP)
    if r >= CHANCE.scrap.mimic + CHANCE.scrap.heap then return end
    if not is_fulgora(surface, x, y) or host.too_shallow(surface, x, y) then return end
    local scrap = surface.count_entities_filtered { name = "scrap", area = { { x + 0.1, y + 0.1 }, { x + 0.9, y + 0.9 } }, limit = 1 } > 0
    local c = scrap and CHANCE.scrap or CHANCE.floor
    if r >= c.mimic + c.heap then return end
    local v = hash.range(seed, x, y, S_VAR, 1, 4)
    -- the blocking entity still stands during this event; create_entity ignores it
    if r < c.mimic then
        add_dormant(surface, { x + 0.5, y + 0.5 }, v, true)
    else
        add_heap(surface, { x + 0.5, y + 0.5 }, v)
    end
end

-- Dormant turret -> walking mimic (it has already unfolded and shouted).
function fulgora.wake(dormant, target)
    if not (dormant and dormant.valid) then return nil end
    local surface, pos, v = dormant.surface, dormant.position, L.DORMANT_VAR[dormant.name] or 1
    local ratio = dormant.health / dormant.max_health
    dormant.destroy()
    local u = surface.create_entity { name = L.MIMIC, position = pos, force = "enemy", direction = DORMANT_DIRS[v] }
    if not u then return nil end
    u.health = u.max_health * ratio
    L.track(u, "mimic")
    if not L.hunt(u, target) then L.hunt(u, L.nearest_target(surface, pos)) end
    return u
end

-- A mimic woken by script (summons): unfold in place, then wake.
local function emerge(surface, pos, v, target)
    local d = add_dormant(surface, pos, v, false)
    if not d then return false end
    if target and target.valid then
        -- the turret engages anything in range by itself; give it a nudge
        pcall(function() d.shooting_target = target end)
    end
    return true
end

local function refold(u)
    local surface, pos = u.surface, u.position
    local o = u.orientation
    local best, bd = 1, 9
    for v, dir in pairs(DORMANT_DIRS) do
        local d = math.abs(((o - dir / 16) + 0.5) % 1 - 0.5)
        if d < bd then best, bd = v, d end
    end
    L.st().units[u.unit_number] = nil
    local ratio = u.health / u.max_health
    u.destroy()
    local e = surface.create_entity { name = "awe-scrap-mimic-refold-" .. best, position = pos }
    L.voice(surface, "mimic", "idle", pos)
    if e then
        L.st().timers[script.register_on_object_destroyed(e)] = { kind = "refolded", si = surface.index, x = pos.x, y = pos.y, v = best, hp = ratio }
    end
end

-- ── skitters ───────────────────────────────────────────────────────────────
local function spawn_skitters(surface, pos, n, target)
    local out = {}
    for i = 1, n do
        local a = 2 * math.pi * i / n
        local p = surface.find_non_colliding_position(L.SKITTER, { pos.x + math.cos(a), pos.y + math.sin(a) }, 4, 0.3)
        if p then
            local u = surface.create_entity { name = L.SKITTER, position = p, force = "enemy" }
            if u then
                L.track(u, "skitter")
                if not L.hunt(u, target) then
                    L.cmd(u, { type = defines.command.attack_area, destination = p, radius = 14 })
                end
                out[#out + 1] = u
            end
        end
    end
    return out
end

local function on_died(event)
    local e = event.entity
    local s = L.st()
    if e.unit_number then s.units[e.unit_number] = nil end
    local surface, pos = e.surface, e.position
    if e.name == L.MIMIC or e.name == L.MIMIC_CALM or L.DORMANT_VAR[e.name] then
        local n = 3 + math.floor(hash.roll(L.seed_of(surface), math.floor(pos.x), math.floor(pos.y), S_BURST + game.tick % 97) * 3)
        if L.DORMANT_VAR[e.name] then n = 2 end
        spawn_skitters(surface, pos, n, event.cause)
        surface.spill_item_stack { position = pos, stack = { name = "scrap", count = 20 + 4 * n }, enable_looted = true, allow_belts = false }
    end
end

-- ── the one place awake creatures think ────────────────────────────────────
local function on_command_completed(event)
    local s = storage.fulgora
    local rec = s and s.units[event.unit_number]
    if not rec then return end
    local u = rec.e
    if not (u and u.valid) then s.units[event.unit_number] = nil; return end
    if event.result == defines.behavior_result.fail then
        rec.fails = rec.fails + 1
    else
        rec.fails = 0
    end
    local surface, pos = u.surface, u.position
    if rec.kind == "wraith" then
        if rec.fails > 3 then rec.fails = 0; L.cmd(u, { type = defines.command.wander, radius = 6, ticks_to_wait = 240 }); return end
        return wraith.step(u, rec, event.result)
    end
    local target = rec.fails <= 2 and L.nearest_target(surface, pos) or nil
    if rec.kind == "mimic" then
        if target then
            if rec.state ~= "hunt" then
                L.voice(surface, "mimic", "aggro", pos)
                u = L.swap(u, L.MIMIC)       -- mad again: the faster twin
            end
            rec.state = "hunt"
            L.hunt(u, target)
        elseif rec.state == "hunt" then
            rec.state = "settle"     -- look around a while, then lie in wait again
            u = L.swap(u, L.MIMIC_CALM)
            L.cmd(u, { type = defines.command.wander, radius = 3, ticks_to_wait = 600 })
        else
            refold(u)
        end
    else -- skitter
        if target then
            if u.name ~= L.SKITTER then u = L.swap(u, L.SKITTER); L.voice(surface, "scrapskitter", "aggro", pos) end
            rec.state = "hunt"
            L.hunt(u, target)
        elseif rec.state == "hunt" then
            rec.state = "calm"
            u = L.swap(u, L.SKITTER_CALM)
            L.cmd(u, { type = defines.command.wander, radius = 5, ticks_to_wait = 600 })
        else
            s.units[u.unit_number] = nil
            surface.create_entity { name = "awe-skitter-pop", position = pos }
            u.destroy()    -- burrows back into the scrap
        end
    end
end

-- ── summons ────────────────────────────────────────────────────────────────
-- Where skitters and mimics come out: the host's emerge point (a rock face
-- with a cave host, open ground out of sight elsewhere).
-- nil when the host has no place for them: never on top of the target.
local function emerge_spot(surface, pos, min_r, max_r)
    local at = host.emerge_point(surface, pos, "wall", min_r, max_r)
    if not at then return nil end
    return surface.find_non_colliding_position(L.SKITTER, at, 6, 0.5) or at
end

function fulgora.summon(surface, position, intensity)
    if not L.ENABLED then return false end
    if not is_fulgora(surface, position.x, position.y) then return false end
    intensity = math.max(1, math.min(3, intensity or 1))
    local target = L.nearest_target(surface, position, 24)
    local spot = emerge_spot(surface, position, 8, 20)
    if not spot then return false end
    local n = 4 + math.floor(hash.roll(L.seed_of(surface), math.floor(position.x), math.floor(position.y), S_SPOT + game.tick % 113) * 5)
    spawn_skitters(surface, spot, intensity == 1 and n or 3, target)
    if intensity >= 2 then
        local d = surface.find_entities_filtered { name = L.DORMANT, position = position, radius = 40, limit = 1 }[1]
        if d then
            -- the turret unfolds and strikes by itself once it has a target
            d.disabled_by_script = false
            if target then pcall(function() d.shooting_target = target end) end
        else
            local p = surface.find_non_colliding_position(L.MIMIC, spot, 8, 0.5)
            if p then emerge(surface, p, 1 + game.tick % 4, target) end
        end
    end
    if intensity >= 3 and wraith.count(surface, position) < wraith.CAP then
        wraith.spawn(surface, spot, true, true)
    end
    return true
end

-- ── timers ─────────────────────────────────────────────────────────────────

local function on_destroyed(event)
    local s = storage.fulgora
    local t = s and s.timers[event.registration_number]
    if not t then return end
    s.timers[event.registration_number] = nil
    if t.kind == "unit" then
        local r = s.units[t.un]
        if r and not (r.e and r.e.valid) then s.units[t.un] = nil end
    elseif t.kind == "chain" then
        wraith.chain_from(t.first)
    elseif t.kind == "arm" then
        if t.entity and t.entity.valid then t.entity.disabled_by_script = false end
    elseif t.kind == "refolded" then
        local surface = game.surfaces[t.si]
        if surface then
            local d = add_dormant(surface, { t.x, t.y }, t.v, true)
            if d then d.health = d.max_health * (t.hp or 1) end
        end
    elseif t.kind == "demo" and fulgora.on_demo_timer then
        fulgora.on_demo_timer()
    end
end

-- Fulgora's three enemies. Wave: scrap skitters out of the land. Flyer:
-- Arc Wraiths (they hover over walls and rock). Boss: the Scrap Mimic, woken
-- from a heap nearby or unfolding out of the land (it also stays an ambush
-- among the scrap a host's digs uncover).
local function fauna_wave(surface, pos, size)
    if not is_fulgora(surface, pos.x, pos.y) then return 0 end
    local target = L.nearest_target(surface, pos, 24)
    local spot = emerge_spot(surface, pos, 8, 20)
    if not spot then return 0 end
    size = math.max(1, math.min(20, size))
    spawn_skitters(surface, spot, size, target)
    return size
end
local function fauna_flyer(surface, pos, size)
    if not is_fulgora(surface, pos.x, pos.y) then return 0 end
    local room = wraith.CAP - wraith.count(surface, pos)
    local n = math.max(0, math.min(size, room, 4))
    local spot = emerge_spot(surface, pos, 8, 20)
    if not spot then return 0 end
    local made = 0
    for _ = 1, n do
        local u = wraith.spawn(surface, spot, true, true)
        if u then
            made = made + 1
            local rec = L.st().units[u.unit_number]
            if rec then rec.leave_at = game.tick + 90 * 60 end
        end
    end
    return made
end
local function fauna_boss(surface, pos, tier)
    if not is_fulgora(surface, pos.x, pos.y) then return false end
    local target = L.nearest_target(surface, pos, 24)
    local d = surface.find_entities_filtered { name = L.DORMANT, position = pos, radius = 40, limit = 1 }[1]
    if d then
        d.disabled_by_script = false
        if target then pcall(function() d.shooting_target = target end) end
        return true
    end
    local spot = emerge_spot(surface, pos, 8, 20)
    if not spot then return false end
    local p = surface.find_non_colliding_position(L.MIMIC, spot, 8, 0.5)
    return p ~= nil and emerge(surface, p, 1 + game.tick % 4, target)
end

function fulgora.register(bus)
    if not L.ENABLED then return end
    require("scripts.registry").register("fulgora", { wave = fauna_wave, flyer = fauna_flyer, boss = fauna_boss })
    bus.init(function() L.st() end)
    local blocking = {}
    for _, n in pairs(host.blocking_names()) do blocking[#blocking + 1] = { filter = "name", name = n } end
    if #blocking > 0 then
        bus.on(defines.events.on_player_mined_entity, on_uncover, blocking)
        bus.on(defines.events.on_robot_mined_entity, on_uncover, blocking)
        bus.on(defines.events.on_entity_died, on_uncover, blocking)
    end
    local died = {}
    for n in pairs(L.KIND) do died[#died + 1] = { filter = "name", name = n } end
    for _, n in pairs(L.DORMANT) do died[#died + 1] = { filter = "name", name = n } end
    bus.on(defines.events.on_entity_died, on_died, died)
    bus.on(defines.events.on_ai_command_completed, on_command_completed)
    bus.on(defines.events.on_object_destroyed, on_destroyed)
    bus.on(defines.events.on_script_trigger_effect, function(event)
        local id = event.effect_id
        if id == "awe-mimic-wake" then
            local d = event.source_entity
            if d and d.valid and L.DORMANT_VAR[d.name] then fulgora.wake(d, event.target_entity) end
        elseif id == "awe-lightning-strike" then
            local surface = game.surfaces[event.surface_index]
            local pos = event.target_position or event.source_position
            if surface and pos then wraith.on_storm(surface, pos) end
        end
    end)
end

-- for the dev scenes (scripts/scenes/demo_fulgora.lua) and tests
fulgora.L, fulgora.wraith = L, wraith
fulgora.add_dormant, fulgora.add_heap, fulgora.emerge, fulgora.refold = add_dormant, add_heap, emerge, refold
fulgora.spawn_skitters = spawn_skitters
fulgora.on_demo_timer = nil   -- set by the dev scenes

return fulgora
