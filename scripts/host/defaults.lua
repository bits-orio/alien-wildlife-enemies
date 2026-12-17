-- Open-world answers to the cold host questions, used when no mod provides
-- the awe-host remote interface (or that interface lacks the function).
local open = require("scripts.host.open")
local hash = require("scripts.lib.hash")

local defaults = {}

local REGIONS = { vulcanus = true, gleba = true, fulgora = true, aquilo = true }
local S_EMERGE = 8101
local SIGHT = 32         -- a wall-emerger comes out at least this far from every connected player, if it can
local COVER_TYPES = { "cliff", "simple-entity" }

-- The planet a surface stands for (MTS planet copies "mts-<planet>-<n>" too).
function defaults.region(surface)
    local planet = surface.planet
    if not planet then return nil end
    local name = planet.name
    name = name:match("^mts%-(.+)%-%d+$") or name
    return REGIONS[name] and name or nil
end

function defaults.too_shallow()
    return false
end

local function players_on(surface)
    local out = {}
    for _, p in pairs(game.connected_players) do
        if p.surface_index == surface.index then out[#out + 1] = p.position end
    end
    return out
end

local function sight_gap(pos, eyes)
    local best = math.huge
    for _, q in pairs(eyes) do
        local d = math.sqrt((q.x - pos.x) ^ 2 + (q.y - pos.y) ^ 2)
        if d < best then best = d end
    end
    return best
end

-- The foot of a cliff or rock between min_r and max_r of `near`, on the
-- side facing it: wall-emergers come out of the land itself.
local function cover_foot(surface, near, min_r, max_r)
    local list = surface.find_entities_filtered { position = near, radius = max_r, type = COVER_TYPES, limit = 32 }
    local best, bd
    for _, e in pairs(list) do
        local p = e.position
        local d = math.sqrt((p.x - near.x) ^ 2 + (p.y - near.y) ^ 2)
        if d >= min_r and (not bd or d < bd) then
            local foot = { x = p.x + (near.x - p.x) / d * 1.5, y = p.y + (near.y - p.y) / d * 1.5 }
            if open.is_open(surface, foot.x, foot.y) then best, bd = foot, d end
        end
    end
    return best
end

-- Open ground on a ring around `near`, as far from every connected player
-- as the ring allows (out of their sight when it can be).
local function out_of_sight(surface, near, min_r, max_r)
    local eyes = players_on(surface)
    local a0 = hash.roll(math.floor(near.x), math.floor(near.y), game.tick, S_EMERGE) * 2 * math.pi
    local best, bgap
    for k = 0, 15 do
        local a = a0 + k / 16 * 2 * math.pi
        for _, d in pairs({ max_r, (min_r + max_r) / 2 }) do
            local p = { x = near.x + math.cos(a) * d, y = near.y + math.sin(a) * d }
            if open.is_open(surface, p.x, p.y) then
                local gap = sight_gap(p, eyes)
                if gap >= SIGHT then return p end
                if not bgap or gap > bgap then best, bgap = p, gap end
            end
        end
    end
    return best
end

-- Flyers come down out of the sky onto open ground near the target.
local function from_sky(surface, near, min_r, max_r)
    local a0 = hash.roll(math.floor(near.x), math.floor(near.y), game.tick, S_EMERGE + 1) * 2 * math.pi
    for k = 0, 23 do
        local a = a0 + k / 24 * 2 * math.pi
        local d = min_r + (k % 4) * (max_r - min_r) / 4
        local p = { x = near.x + math.cos(a) * d, y = near.y + math.sin(a) * d }
        if open.is_open(surface, p.x, p.y) then return p end
    end
    return open.is_open(surface, near.x, near.y) and { x = near.x, y = near.y } or nil
end

function defaults.emerge_point(surface, near, how, min_r, max_r)
    min_r, max_r = min_r or 6, max_r or 24
    if how == "ceiling" then return from_sky(surface, near, min_r, max_r) end
    return cover_foot(surface, near, min_r, max_r) or out_of_sight(surface, near, min_r, max_r)
end

-- The nearest liquid tile within r (lava, water, oil ocean, ammonia...).
function defaults.find_pool(surface, x, y, r)
    local tiles = surface.find_tiles_filtered { position = { x, y }, radius = r, collision_mask = "water_tile", limit = 64 }
    local best, bd
    for _, t in pairs(tiles) do
        local p = t.position
        local d = (p.x - x) ^ 2 + (p.y - y) ^ 2
        if not bd or d < bd then best, bd = { p.x, p.y }, d end
    end
    return best
end

return defaults
