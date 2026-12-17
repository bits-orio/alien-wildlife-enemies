-- The hot host question, answered locally (no remote call): is the tile at
-- (x, y) open ground a creature can stand on, rise out of or fly over?
--   * not void: out-of-map, empty space, or any tile the player collides
--     with that is not a liquid (liquids count as open: a host's pools,
--     Vulcanus lava, Aquilo's ocean; the wyrm swims over them);
--   * no blocking entity on it (host rules: blocking_names / _prefixes,
--     e.g. a cave host's rock faces). With no blocking rules: one tile read.
-- Both lookup tables come from prototypes, built once per load: the same
-- on every peer.
--
--   open.is_open(surface, x, y)      one answer, straight from the engine
--   open.memo(surface) -> fn(x, y)   many answers for one burst of work (a
--       crossing plan, a wave's edge tiles): blocking entities are fetched
--       once per 16x16 block, every tile answered once. Lives only for the
--       caller's own call, so it is never stale and never shared.
--   open.cached(cache, surface, x, y)  an answer kept in `cache`, a table in
--       a creature group's storage record (same on every peer; it lives and
--       dies with the group, so tiles opened meanwhile read as before)
local rules = require("scripts.host.rules")

local open = {}

local BLOCK = 16
local KEY_X = 4194304

local void_tiles
local function build_void()
    local v = {}
    for name, t in pairs(prototypes.tile) do
        local layers = t.collision_mask.layers
        if layers.out_of_map or layers.empty_space or (layers.player and not layers.water_tile) then v[name] = true end
    end
    return v
end

local blocking -- list of names, or false when no host blocks anything
local function blocking_names()
    if blocking == nil then
        local names = rules.get().blocking_names
        blocking = #names > 0 and names or false
    end
    return blocking
end

-- Dev counters (awe-dev count_open): which callers ask, and how many engine
-- queries that costs. Log output only; never changes an answer.
local counts
local function count(what, level)
    local info = debug.getinfo(level, "Sl")
    local key = what .. " " .. info.short_src:gsub("^.*/scripts/", "") .. ":" .. info.currentline
    counts[key] = (counts[key] or 0) + 1
end
function open.count(on)
    local out = counts
    counts = on and {} or nil
    return out
end

local function engine(kind)
    if counts then counts["engine " .. kind] = (counts["engine " .. kind] or 0) + 1 end
end

local function tile_open(surface, fx, fy)
    void_tiles = void_tiles or build_void()
    engine("get_tile")
    local tile = surface.get_tile(fx, fy)
    return tile.valid and not void_tiles[tile.name] -- not generated, or void
end

function open.is_open(surface, x, y)
    if counts then count("is_open", 3) end
    local fx, fy = math.floor(x), math.floor(y)
    if not tile_open(surface, fx, fy) then return false end
    local names = blocking_names()
    if not names then return true end
    engine("count_entities (one tile)")
    return surface.count_entities_filtered { area = { { fx + 0.1, fy + 0.1 }, { fx + 0.9, fy + 0.9 } },
        name = names, limit = 1 } == 0
end

-- The tiles of one block that a blocking entity stands on.
local function closed_in_block(surface, names, bx, by)
    local closed = {}
    local x0, y0 = bx * BLOCK, by * BLOCK
    engine("find_entities (16x16 block)")
    for _, e in pairs(surface.find_entities_filtered { area = { { x0, y0 }, { x0 + BLOCK, y0 + BLOCK } }, name = names }) do
        local p = e.position
        closed[math.floor(p.x) * KEY_X + math.floor(p.y)] = true
    end
    return closed
end

function open.memo(surface)
    local tiles, blocks = {}, {}
    local names = blocking_names()
    return function(x, y)
        if counts then count("memo", 3) end
        local fx, fy = math.floor(x), math.floor(y)
        local key = fx * KEY_X + fy
        local v = tiles[key]
        if v ~= nil then return v end
        v = tile_open(surface, fx, fy)
        if v and names then
            local bx, by = math.floor(fx / BLOCK), math.floor(fy / BLOCK)
            local bkey = bx * KEY_X + by
            local closed = blocks[bkey]
            if not closed then
                closed = closed_in_block(surface, names, bx, by)
                blocks[bkey] = closed
            end
            v = not closed[key]
        end
        tiles[key] = v
        return v
    end
end

function open.cached(cache, surface, x, y)
    if counts then count("cached", 3) end
    local key = math.floor(x) * KEY_X + math.floor(y)
    local v = cache[key]
    if v == nil then
        v = open.is_open(surface, x, y)
        cache[key] = v
    end
    return v
end

function open.blocking_names()
    return blocking_names() or {}
end

return open
