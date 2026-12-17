-- Carry out a raid plan (scripts/director/plan.lua) at a target: bosses
-- first, then flyers, then the walking wave; flyers or bosses that cannot
-- come (caps full) walk instead. Returns a short description, or nil when
-- nothing came. Used by AWE's own director and by the "awe-dev" raid call.
local registry = require("scripts.registry")
local plan = require("scripts.director.plan")

local raid = {}

local function bosses(region, surface, target, p, parts)
    local n = 0
    for _ = 1, p.bosses do
        if registry.boss(region, surface, target, p.tier) then n = n + 1 end
    end
    if n > 0 then parts[#parts + 1] = n .. "x " .. region .. " boss t" .. p.tier end
    -- no boss could come (one already out): a full wave instead
    if p.bosses > 0 and n == 0 then p.wave = math.max(p.wave, plan.wave_size(p.danger)) end
end

function raid.run(region, surface, target, p)
    local parts = {}
    bosses(region, surface, target, p, parts)
    if p.flyers > 0 then
        local f = registry.flyer(region, surface, target, p.flyers)
        if f > 0 then parts[#parts + 1] = f .. " " .. region .. " flyers" end
        p.wave = p.wave + (p.flyers - f)
    end
    if p.wave > 0 then
        local n = registry.wave(region, surface, target, p.wave)
        if n > 0 then parts[#parts + 1] = n .. " " .. region .. " wave" end
    end
    if #parts == 0 then return nil end
    return table.concat(parts, " + ")
end

return raid
