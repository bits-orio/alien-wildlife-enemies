-- The wildlife registry. Each planet region has three kinds of enemy: a
-- small one that comes in waves, a flyer that comes over walls (mostly
-- airborne), and a boss that usually comes alone but, as danger rises, in
-- numbers or with an escort. Creature modules register their region's
-- summoners here; directors (AWE's own, scripts/director/director.lua, or a
-- host's through the "awe" remote interface, scripts/api.lua) decide what
-- comes.
--
--   registry.register(region, {
--       wave = function(surface, pos, size) return count_spawned end,
--       flyer = function(surface, pos, size) return count_spawned end,
--       boss = function(surface, pos, tier) return true_if_started end,
--   })
--   region: "vulcanus" | "gleba" | "fulgora" | "aquilo"
--   size:   number of small creatures wanted (the summoner may cap it)
--   tier:   1..3 strength of the boss (the summoner maps it to health etc.)
--
-- Registration happens in the main chunk (module register functions), never
-- at runtime, so every peer holds the same table.
local registry = {}

local regions = {}

function registry.register(region, summoners)
    regions[region] = summoners
end

function registry.get(region)
    return regions[region]
end

-- What a region can field: { wave = bool, flyer = bool, boss = bool }.
function registry.has(region)
    local r = regions[region]
    return { wave = r ~= nil and r.wave ~= nil, flyer = r ~= nil and r.flyer ~= nil, boss = r ~= nil and r.boss ~= nil }
end

function registry.regions()
    local out = {}
    for name in pairs(regions) do out[#out + 1] = name end
    table.sort(out)
    return out
end

function registry.wave(region, surface, pos, size)
    local r = regions[region]
    if not (r and r.wave) then return 0 end
    return r.wave(surface, pos, size) or 0
end

function registry.flyer(region, surface, pos, size)
    local r = regions[region]
    if not (r and r.flyer) then return 0 end
    return r.flyer(surface, pos, size) or 0
end

function registry.boss(region, surface, pos, tier)
    local r = regions[region]
    if not (r and r.boss) then return false end
    return r.boss(surface, pos, tier) and true or false
end

return registry
