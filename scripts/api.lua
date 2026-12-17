-- The public remote interface "awe", for a host's own director (a cave host calls
-- it from its noise director) or any other mod:
--   wave(region, surface_index, x, y, size) -> count coming
--   flyer(region, surface_index, x, y, size) -> count coming
--   boss(region, surface_index, x, y, tier) -> started (bool)
--   has(region) -> { wave = bool, flyer = bool, boss = bool }
--   plan(intensity, evolution, roll, region) -> the raid plan AWE's own
--       director would make ({ danger, wave, flyers, bosses, tier })
--   raid(region, surface_index, x, y, plan) -> summary string or nil: the
--       whole plan in one call (bosses, then flyers, then the wave; a boss
--       that cannot come becomes a full wave, flyers that cannot come walk).
--       `plan` is a table like plan() returns; a host's director builds it
--       itself (same rules) and pays for one remote call per raid.
-- has() is fixed for a load (registration happens in the main chunk): ask
-- once and keep the answer.
-- region: "vulcanus" | "gleba" | "fulgora" | "aquilo". The summoners check
-- the region themselves (host.region) and cap what is out at once.
local registry = require("scripts.registry")
local plan = require("scripts.director.plan")
local raid = require("scripts.director.raid")

local api = {}

local function surface_of(si)
    local surface = game.get_surface(si)
    return surface and surface.valid and surface or nil
end

local function call(kind, region, si, x, y, n)
    local surface = surface_of(si)
    if not (surface and type(x) == "number" and type(y) == "number") then return nil end
    return registry[kind](region, surface, { x = x, y = y }, n)
end

api.functions = {
    wave = function(region, si, x, y, size) return call("wave", region, si, x, y, size or 8) or 0 end,
    flyer = function(region, si, x, y, size) return call("flyer", region, si, x, y, size or 4) or 0 end,
    boss = function(region, si, x, y, tier) return call("boss", region, si, x, y, tier or 1) or false end,
    has = function(region) return registry.has(region) end,
    raid = function(region, si, x, y, p)
        local surface = surface_of(si)
        if not (surface and type(p) == "table" and registry.get(region)) then return nil end
        local clean = { danger = tonumber(p.danger) or 0, wave = tonumber(p.wave) or 0, flyers = tonumber(p.flyers) or 0,
            bosses = tonumber(p.bosses) or 0, tier = tonumber(p.tier) or 1 }
        return raid.run(region, surface, { x = x, y = y }, clean)
    end,
    plan = function(intensity, evo, roll, region)
        return plan.plan(intensity or 1, evo or 0, roll or 0.5, registry.has(region))
    end,
}

function api.register()
    remote.add_interface("awe", api.functions)
end

return api
