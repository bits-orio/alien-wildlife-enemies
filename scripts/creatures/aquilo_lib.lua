-- Shared helpers of the Aquilo wildlife (Rime Crawler waves, Glacier Hulk,
-- Shard Harrier flights). Reaches the host only through scripts/host.lua.
local host = require("scripts.host")
local hash = require("scripts.lib.hash")
local edges = require("scripts.edges")

local L = {}
L.host = host
L.STEP = 30                 -- ticks between steps while anything is out
L.WATCH_R2 = 56 * 56        -- "about a screen" from a connected player
L.S_PICK, L.S_FX = 7401, 7402

function L.st()
    local s = storage.aquilo
    if not s then
        s = { next_id = 1, waves = {}, hulks = {}, flights = {}, frozen = {} }
        storage.aquilo = s
    end
    return s
end

function L.new_id()
    local s = L.st()
    local id = s.next_id
    s.next_id = id + 1
    return id
end

-- set by the module: switches its keyed tick handler on
L.wake = function() end

function L.premul(c, a) return { r = c[1] * a, g = c[2] * a, b = c[3] * a, a = a } end
L.CALM = { 0.3, 0.92, 1.0 }
L.HUNT = { 0.66, 0.52, 1.0 }

-- Is a connected player within about a screen of pos? (visual-only effects)
function L.watched(surface, pos)
    for _, p in pairs(game.connected_players) do
        if p.surface == surface then
            local q = p.position
            if (q.x - pos.x) ^ 2 + (q.y - pos.y) ^ 2 < L.WATCH_R2 then return true end
        end
    end
    return false
end

function L.voice(surface, creature, kind, pos, vol)
    surface.play_sound { path = "awe-" .. creature .. "-" .. kind, position = pos, volume_modifier = vol or 1 }
end

function L.dist2(a, b) return (a.x - b.x) ^ 2 + (a.y - b.y) ^ 2 end

function L.roll(seed, a, b, stream) return hash.roll(seed, a, b, stream or L.S_PICK) end

-- Swap a unit for another prototype in place (calm <-> hunting look);
-- health ratio and facing carry over. Returns the new unit (or the old one).
function L.swap(u, name)
    if not (u and u.valid) or u.name == name then return u end
    local ratio = u.health / u.max_health
    local n = u.surface.create_entity { name = name, position = u.position, force = u.force, direction = u.direction }
    if not n then return u end
    n.health = n.max_health * ratio
    u.destroy()
    return n
end

-- Where creatures come out of the land within r of p (scripts/edges.lua).
function L.edge_tiles(surface, p, r) return edges.tiles(surface, p, r) end

function L.nearest(list, p)
    local best, bd
    for _, e in pairs(list) do
        local d = L.dist2(e, p)
        if not bd or d < bd then best, bd = e, d end
    end
    return best
end

-- Drop invalid units from rec.units; returns the live count.
function L.compact(rec)
    local live = {}
    for _, u in pairs(rec.units) do
        if u.valid then live[#live + 1] = u end
    end
    rec.units = live
    if (rec.cursor or 1) > #live then rec.cursor = 1 end
    return #live
end

-- Call fn(unit, index) for up to `budget` units, round robin across steps.
function L.each_budget(rec, budget, fn)
    local n = #rec.units
    if n == 0 then return end
    local i = rec.cursor or 1
    for _ = 1, math.min(budget, n) do
        if i > n then i = 1 end
        local u = rec.units[i]
        if u.valid then
            local r = fn(u, i)
            if r and r ~= u then rec.units[i] = r end
        end
        i = i + 1
    end
    rec.cursor = i
end

return L
