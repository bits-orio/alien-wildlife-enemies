-- Names, tuning and helpers shared by the Fulgora wildlife: the Scrap Mimic
-- and Scrap Skitters (scripts/creatures/fulgora.lua) and the Arc Wraith
-- (scripts/creatures/fulgora_wraith.lua).
local L = {}

L.MIMIC, L.HEAP = "awe-scrap-mimic", "awe-scrap-heap"
L.MIMIC_CALM = "awe-scrap-mimic-calm"   -- settling (mad twins are a bit faster)
L.SKITTER, L.SKITTER_CALM = "awe-scrap-skitter", "awe-scrap-skitter-calm"
L.WRAITH, L.WRAITH_CALM = "awe-arc-wraith", "awe-arc-wraith-calm"
L.DORMANT, L.DORMANT_VAR = {}, {}
for v = 1, 4 do
    L.DORMANT[v] = "awe-scrap-mimic-dormant-" .. v
    L.DORMANT_VAR[L.DORMANT[v]] = v
end
L.ENABLED = prototypes.entity[L.MIMIC] ~= nil
L.KIND = { [L.MIMIC] = "mimic", [L.MIMIC_CALM] = "mimic", [L.SKITTER] = "skitter", [L.SKITTER_CALM] = "skitter",
    [L.WRAITH] = "wraith", [L.WRAITH_CALM] = "wraith" }

local HUNT_R = 22
local TARGET_TYPES = { "character", "car", "spider-vehicle", "mining-drill", "assembling-machine", "furnace",
    "lab", "inserter", "electric-pole", "turret", "ammo-turret", "electric-turret", "radar", "transport-belt" }
local VIEW_R2 = 56 * 56   -- visual-only effects only within about a screen of a player

function L.st()
    storage.fulgora = storage.fulgora or {}
    local s = storage.fulgora
    s.units = s.units or {}     -- unit_number -> {kind, state, fails, fed, cycle}
    s.timers = s.timers or {}   -- registration number -> {kind, ...}
    s.demo = s.demo or {}
    return s
end

function L.seed_of(surface) return surface.map_gen_settings.seed % 65536 end

function L.watched(surface, pos)
    for _, p in pairs(game.connected_players) do
        if p.surface == surface then
            local q = p.position
            if (q.x - pos.x) ^ 2 + (q.y - pos.y) ^ 2 < VIEW_R2 then return true end
        end
    end
    return false
end

function L.voice(surface, creature, kind, pos)
    surface.play_sound { path = "awe-" .. creature .. "-" .. kind, position = pos }
end

-- A timer: an invisible explosion lives exactly n ticks (30, 60, 480).
function L.timer(surface, pos, n, rec)
    local e = surface.create_entity { name = "awe-fulgora-timer-" .. n, position = pos }
    if not e then return end
    L.st().timers[script.register_on_object_destroyed(e)] = rec
end

function L.nearest_target(surface, pos, r)
    local list = surface.find_entities_filtered { position = pos, radius = r or HUNT_R, type = TARGET_TYPES, limit = 24 }
    local best, bd
    for _, e in pairs(list) do
        local f = e.force.name
        if f ~= "enemy" and f ~= "neutral" and e.destructible then
            local d = (e.position.x - pos.x) ^ 2 + (e.position.y - pos.y) ^ 2
            if not bd or d < bd then best, bd = e, d end
        end
    end
    return best
end

function L.cmd(u, c)
    c.distraction = c.distraction or defines.distraction.by_enemy
    u.commandable.set_command(c)
end

function L.hunt(u, target)
    if target and target.valid then
        L.cmd(u, { type = defines.command.attack, target = target })
        return true
    end
    return false
end

function L.track(u, kind, state)
    local rec = { e = u, kind = kind, state = state or "hunt", fails = 0, fed = 0, cycle = 0 }
    local s = L.st()
    s.units[u.unit_number] = rec
    -- forget it however it goes (other scripts may destroy units too)
    s.timers[script.register_on_object_destroyed(u)] = { kind = "unit", un = u.unit_number }
    return rec
end

-- Swap a unit for its calm or aggressive twin (same place, same health).
function L.swap(u, name)
    if u.name == name then return u end
    local s = L.st()
    local rec = s.units[u.unit_number]
    local ratio = u.health / u.max_health
    local n = u.surface.create_entity { name = name, position = u.position, force = u.force, direction = u.direction }
    if not n then return u end
    n.health = n.max_health * ratio
    s.units[u.unit_number] = nil
    u.destroy()
    if rec then
        rec.e = n
        s.units[n.unit_number] = rec
        s.timers[script.register_on_object_destroyed(n)] = { kind = "unit", un = n.unit_number }
    end
    return n
end

return L
