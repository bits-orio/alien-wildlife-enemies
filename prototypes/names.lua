-- Locale keys for every creature prototype (locale/en/awe.cfg): calm and
-- mad twins, tiers and dormant forms share their creature's name and
-- description; corpses and parts get their own name. First match wins.
if not mods["space-age"] then return end

local KEYS = {
    { "^awe%-cinder%-mite%-corpse", "cinder-mite-corpse", false },
    { "^awe%-cinder%-mite", "cinder-mite", true },
    { "^awe%-cinder%-scorch", "cinder-scorch", false },
    { "^awe%-emberwing%-corpse", "emberwing-corpse", false },
    { "^awe%-emberwing", "emberwing", true },
    { "^awe%-wyrm%-hitbox", "magma-wyrm", true },
    { "^awe%-gleba%-stalker%-leg", "mire-stalker-leg", false },
    { "^awe%-gleba%-stalker%-corpse", "mire-stalker-corpse", false },
    { "^awe%-gleba%-stalker", "mire-stalker", true },
    { "^awe%-gleba%-skitterer%-corpse", "mire-skitterer-corpse", false },
    { "^awe%-gleba%-skitterer", "mire-skitterer", true },
    { "^awe%-gleba%-bloatfly%-corpse", "bloat-fly-corpse", false },
    { "^awe%-gleba%-bloatfly", "bloat-fly", true },
    { "^awe%-scrap%-mimic%-corpse", "scrap-mimic-corpse", false },
    { "^awe%-scrap%-mimic", "scrap-mimic", true },
    { "^awe%-scrap%-heap", "scrap-heap", true },
    { "^awe%-scrap%-skitter%-corpse", "scrap-skitter-corpse", false },
    { "^awe%-scrap%-skitter", "scrap-skitter", true },
    { "^awe%-arc%-wraith", "arc-wraith", true },
    { "^awe%-rime%-crawler%-corpse", "rime-crawler-corpse", false },
    { "^awe%-rime%-crawler", "rime-crawler", true },
    { "^awe%-shard%-harrier%-corpse", "shard-harrier-corpse", false },
    { "^awe%-shard%-harrier", "shard-harrier", true },
    { "^awe%-glacier%-hulk%-corpse", "glacier-hulk-corpse", false },
    { "^awe%-glacier%-hulk", "glacier-hulk", true },
}
local TYPES = { "unit", "spider-unit", "spider-leg", "turret", "simple-entity", "simple-entity-with-force", "corpse", "fire" }

local function key_of(name)
    for _, k in pairs(KEYS) do
        if name:find(k[1]) then return k[2], k[3] end
    end
end

for _, t in pairs(TYPES) do
    for name, p in pairs(data.raw[t] or {}) do
        local key, described = key_of(name)
        if key then
            p.localised_name = { "entity-name.awe-" .. key }
            if described then p.localised_description = { "entity-description.awe-" .. key } end
        end
    end
end
