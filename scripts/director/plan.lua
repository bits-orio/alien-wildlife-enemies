-- What a raid brings, from how dangerous the moment is. Pure arithmetic on
-- its inputs (no game state), so a seed-keyed roll gives the same plan on
-- every peer and in tests. The same rules as the first host's noise director, where
-- they were tuned.
--   intensity  1..3 (local pressure: pollution or spores here, a host's noise)
--   evo        enemy evolution 0..1 on that surface
--   roll       0..1, from a seed-keyed hash
--   has        what the region can field: { wave, flyer, boss } booleans
-- Returns { danger, wave, flyers, bosses, tier }.
local plan = {}

function plan.wave_size(danger)
    return math.floor(5 + 15 * danger + 0.5)
end

function plan.plan(intensity, evo, roll, has)
    has = has or {}
    local danger = math.max(0, math.min(1, 0.55 * evo + 0.25 * (intensity - 1)))
    local p = { danger = danger, wave = 0, flyers = 0, bosses = 0, tier = 1 }
    local boss_chance = has.boss and (0.15 + 0.5 * danger) or 0
    if roll < boss_chance then
        p.bosses = danger > 0.9 and 3 or danger > 0.7 and 2 or 1
        p.tier = danger > 0.66 and 3 or danger > 0.33 and 2 or 1
        if danger > 0.4 then p.wave = math.floor(4 + 8 * danger) end -- escort
    else
        p.wave = plan.wave_size(danger)
    end
    -- part of every wave flies over the walls, more as danger rises
    if has.flyer and p.wave > 0 then
        p.flyers = math.floor(p.wave * (0.15 + 0.35 * danger) + 0.5)
        p.wave = p.wave - p.flyers
    end
    return p
end

return plan
