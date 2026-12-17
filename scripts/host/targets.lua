-- What a creature should go for near a position: the nearest entity of the
-- hosts' preferred types (in rank order), else the nearest military target.
-- Protected types and names (host rules) are never picked. Walls and gates
-- are never picked either: creatures go for what is behind them, as biters
-- do; whether a wall in the way can be hurt is the host rules' business
-- (no rules: it can, as in vanilla).
local rules = require("scripts.host.rules")

local targets = {}

local NEVER_PICK = { wall = true, gate = true }

local function allowed(e, enemy, r)
    return e.valid and e.force ~= enemy and e.force.name ~= "neutral" and not NEVER_PICK[e.type]
        and not r.protected_types[e.type] and not r.protected_names[e.name]
end

local function dist2(e, pos)
    local p = e.position
    return (p.x - pos.x) ^ 2 + (p.y - pos.y) ^ 2
end

local rank -- type -> preference rank, from the rules (prototype data)
local function preferred(surface, pos, radius, enemy, r)
    if #r.preferred == 0 then return nil end
    if not rank then
        rank = {}
        for i, t in pairs(r.preferred) do rank[t] = i end
    end
    local best, bd, brank
    for _, e in pairs(surface.find_entities_filtered { position = pos, radius = radius, type = r.preferred }) do
        if allowed(e, enemy, r) then
            local d, k = dist2(e, pos), rank[e.type]
            if not best or k < brank or (k == brank and d < bd) then best, bd, brank = e, d, k end
        end
    end
    return best
end

local function nearest_military(surface, pos, radius, enemy, r)
    local best, bd
    -- (no `invert` here: it would invert the whole filter, not just the force)
    for _, e in pairs(surface.find_entities_filtered { position = pos, radius = radius, is_military_target = true }) do
        if allowed(e, enemy, r) then
            local d = dist2(e, pos)
            if not best or d < bd then best, bd = e, d end
        end
    end
    return best
end

function targets.pick(surface, pos, radius, force_name)
    local r = rules.get()
    local enemy = game.forces[force_name or "enemy"]
    return preferred(surface, pos, radius, enemy, r) or nearest_military(surface, pos, radius, enemy, r)
end

return targets
