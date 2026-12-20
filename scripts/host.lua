-- The host seam: everything the creatures need from the game they live in.
-- A host mod is optional; it customises AWE in two ways:
--   * data stage: mod-data prototypes of data_type "awe-host-rules"
--     (scripts/host/rules.lua lists the fields);
--   * runtime: a remote interface "awe-host" with any of
--       region(surface_index, x, y) -> "vulcanus"|"gleba"|"fulgora"|"aquilo"|nil
--       too_shallow(surface_index, x, y) -> bool   (no wildlife here)
--       emerge_point(surface_index, {x, y}, how, min_r, max_r) -> {x, y}|nil
--           how = "wall" (comes out of the land) or "ceiling" (flyers)
--       find_pool(surface_index, x, y, r) -> {x, y}|nil
--       sealed(surface_index, x, y, what) -> bool   a floor the host has sealed:
--           what = "land" (flyers do not come down on it) or "rise" (nothing
--           breaks out of the land there: crossings, storm-born wraiths)
--     Functions it lacks fall back to the open-world defaults
--     (scripts/host/defaults.lua).
-- Hot questions never cross a mod boundary: is_open and pick_target are
-- answered here from the merged rules.
--
--   host.is_open(surface, x, y)                open ground (scripts/host/open.lua)
--   host.open_memo(surface) -> fn(x, y)        the same for one burst of work
--   host.open_cached(cache, surface, x, y)     the same, kept in a group's storage table
--   host.pick_target(surface, pos, r, force)   what to wreck (scripts/host/targets.lua)
--   host.region(surface, x, y), host.is_region(surface, x, y, region)
--   host.too_shallow(surface, x, y)
--   host.emerge_point(surface, near, how, min_r, max_r)
--   host.find_pool(surface, x, y, r)
--   host.sealed(surface, x, y, what)
--   host.blocking_names()                      entity names that close a tile
--   host.rules()                               the merged host rules
local open = require("scripts.host.open")
local targets = require("scripts.host.targets")
local rules = require("scripts.host.rules")
local defaults = require("scripts.host.defaults")

local host = {}

local INTERFACE = "awe-host"

host.is_open = open.is_open
host.open_memo = open.memo
host.open_cached = open.cached
host.count_open = open.count
host.pick_target = targets.pick
host.blocking_names = open.blocking_names
host.rules = rules.get

-- Which host functions exist. Interfaces are all registered in the main
-- chunks, so the first runtime look sees the final set: the same on every
-- peer (same mods), safe to keep in a local.
local remote_has
local function has(fn)
    if not remote_has then
        local iface = remote.interfaces[INTERFACE]
        remote_has = {}
        for name in pairs(iface or {}) do remote_has[name] = true end
    end
    return remote_has[fn] == true
end
host.has_remote = has

function host.region(surface, x, y)
    if has("region") then return remote.call(INTERFACE, "region", surface.index, x, y) end
    return defaults.region(surface)
end

function host.is_region(surface, x, y, region)
    return host.region(surface, x, y) == region
end

function host.too_shallow(surface, x, y)
    if has("too_shallow") then return remote.call(INTERFACE, "too_shallow", surface.index, x, y) == true end
    return defaults.too_shallow(surface, x, y)
end

-- Answers of this tick only: one raid asks the same question for its wave,
-- its flyers and its boss. Every peer runs the same calls within a tick and
-- nobody joins mid-tick, so a cache that never outlives its tick is the same
-- everywhere.
local emerge_tick, emerge_seen = -1, {}
local function emerge(surface, near, how, min_r, max_r)
    if has("emerge_point") then
        return remote.call(INTERFACE, "emerge_point", surface.index, { x = near.x, y = near.y }, how, min_r, max_r)
    end
    return defaults.emerge_point(surface, near, how, min_r, max_r)
end

function host.emerge_point(surface, near, how, min_r, max_r)
    if emerge_tick ~= game.tick then emerge_tick, emerge_seen = game.tick, {} end
    local key = table.concat({ surface.index, near.x, near.y, how, min_r or "", max_r or "" }, ":")
    local v = emerge_seen[key]
    if v == nil then
        v = emerge(surface, near, how, min_r, max_r) or false
        emerge_seen[key] = v
    end
    return v or nil
end

-- Sealed floor (the host's research decides, so it is asked at runtime).
-- Cached for the tick like emerge points; without the host function nothing
-- is sealed.
local sealed_tick, sealed_seen = -1, {}
function host.sealed(surface, x, y, what)
    if not has("sealed") then return false end
    if sealed_tick ~= game.tick then sealed_tick, sealed_seen = game.tick, {} end
    local key = surface.index .. ":" .. math.floor(x) .. ":" .. math.floor(y) .. ":" .. what
    local v = sealed_seen[key]
    if v == nil then
        v = remote.call(INTERFACE, "sealed", surface.index, x, y, what) == true
        sealed_seen[key] = v
    end
    return v
end

function host.find_pool(surface, x, y, r)
    if has("find_pool") then return remote.call(INTERFACE, "find_pool", surface.index, x, y, r) end
    return defaults.find_pool(surface, x, y, r)
end

return host
