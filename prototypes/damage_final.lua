-- data-final-fixes: what host mods protect from the wildlife, decided
-- entirely by prototypes (zero script cost, which matters on servers with
-- many teams). Rules come from mod-data prototypes of data_type
-- "awe-host-rules" (any number, from any mod), merged here; this file holds
-- no host names. Fields: see scripts/host/rules.lua.
--
-- With no host protecting anything (a plain game) nothing below the
-- resistances step runs: vanilla enemies stay exactly as they are, and
-- walls take wildlife damage as they take biter damage.
--
-- With protection:
-- 1. Protected types and names get their own trigger target type
--    ("awe-protected") instead of the default "common".
-- 2. Every trigger in an enemy's attack (units, worms, pentapods, and the
--    streams, projectiles, beams and entities those attacks create) only
--    targets the other target types. Referenced prototypes are copied first
--    ("awe-masked-<name>") so the player's weapons that share them still hit
--    walls.
-- 3. The wildlife's own "awe-wildlife" damage is resisted 100% as well
--    (scripted hits through entity.damage ignore target masks).
-- The player's weapons have no mask set, so they still hit walls as before.
if not data.raw["damage-type"]["awe-wildlife"] then return end

local DAMAGE = "awe-wildlife"
local SUPPORT_MASK = "awe-protected"

local HOST = { protected_types = {}, protected_names = {}, unharmed_prefixes = {} }
local seen_type = {}
for _, md in pairs(data.raw["mod-data"] or {}) do
    if md.data_type == "awe-host-rules" and type(md.data) == "table" then
        for _, t in pairs(md.data.protected_types or {}) do
            if not seen_type[t] then seen_type[t] = true; table.insert(HOST.protected_types, t) end
        end
        for _, n in pairs(md.data.protected_names or {}) do table.insert(HOST.protected_names, n) end
        for _, p in pairs(md.data.unharmed_prefixes or {}) do table.insert(HOST.unharmed_prefixes, p) end
    end
end

local function immune(proto)
    proto.resistances = proto.resistances or {}
    for _, r in pairs(proto.resistances) do
        if r.type == DAMAGE then r.percent, r.decrease = 100, 0 return end
    end
    table.insert(proto.resistances, { type = DAMAGE, percent = 100 })
end

-- A host's own scenery (a cave host's rock faces, say): wildlife damage does
-- nothing to it, so creatures never dig for the player. Resistance only, no
-- mask change: the player's weapons and the scenery's own rules stay.
for name, p in pairs(data.raw["simple-entity"] or {}) do
    for _, prefix in pairs(HOST.unharmed_prefixes) do
        if name:sub(1, #prefix) == prefix then immune(p) break end
    end
end

if #HOST.protected_types == 0 and #HOST.protected_names == 0 then return end

data:extend({ { type = "trigger-target-type", name = SUPPORT_MASK } })

local function protect(proto)
    proto.trigger_target_mask = { SUPPORT_MASK }
    immune(proto)
end

for _, t in pairs(HOST.protected_types) do
    for _, p in pairs(data.raw[t] or {}) do protect(p) end
end
for _, name in pairs(HOST.protected_names) do
    for _, list in pairs(data.raw) do
        local p = list[name]
        if p and p.max_health then protect(p) end
    end
end

-- Every target type except the protected one.
local OTHERS = { "common" }
for name in pairs(data.raw["trigger-target-type"] or {}) do
    if name ~= SUPPORT_MASK then OTHERS[#OTHERS + 1] = name end
end

-- Prototypes an attack can create or fire, by the key that names them.
local REF_TYPES = {
    stream = { "stream" },
    projectile = { "projectile", "artillery-projectile" },
    beam = { "beam" },
    entity_name = { "explosion", "fire", "smoke-with-trigger", "sticker", "projectile", "stream",
        "artillery-projectile", "land-mine", "beam" },
    sticker = { "sticker" },
    leg = { "spider-leg" },
}
local copied = {} -- "type/name" -> copy name

local function is_trigger(t)
    return t.action_delivery ~= nil or t.type == "direct" or t.type == "area" or t.type == "line" or t.type == "cluster"
end

local walk
local function copy_ref(kind, name)
    for _, ptype in pairs(REF_TYPES[kind]) do
        local list = data.raw[ptype]
        if list and list[name] then
            local key = ptype .. "/" .. name
            if not copied[key] then
                local c = table.deepcopy(list[name])
                c.name = "awe-masked-" .. name
                c.hidden = true
                copied[key] = c.name
                data:extend({ c })
                walk(c, {})
            end
            return copied[key]
        end
    end
end

walk = function(node, seen)
    if type(node) ~= "table" or seen[node] then return end
    seen[node] = true
    if is_trigger(node) and node.trigger_target_mask == nil then
        node.trigger_target_mask = OTHERS
    end
    for k, v in pairs(node) do
        if type(v) == "string" and REF_TYPES[k] then
            local c = copy_ref(k, v)
            if c then node[k] = c end
        else
            walk(v, seen)
        end
    end
end

-- A "direct" trigger hits its target whatever the target's mask (measured
-- in game: biters still bit walls), so melee becomes a tiny area hit centred
-- on the target, which does honour the mask.
local function areaize(action)
    if type(action) ~= "table" then return action end
    local list = action.type and { action } or action
    for i, a in pairs(list) do
        if a.type == "direct" and a.action_delivery then
            list[i] = {
                type = "area", radius = 0.4, force = a.force,
                trigger_target_mask = OTHERS,
                action_delivery = a.action_delivery,
            }
        end
    end
    return action.type and list[1] or list
end
for _, p in pairs(data.raw.unit or {}) do
    local ammo = p.attack_parameters and p.attack_parameters.ammo_type
    if ammo and ammo.action then ammo.action = areaize(ammo.action) end
end

-- Enemy attackers: units, worms and pentapods (player turrets are other
-- types: ammo-, electric-, fluid-turret).
for _, t in pairs({ "unit", "turret" }) do
    for _, p in pairs(data.raw[t] or {}) do
        if p.attack_parameters then walk(p.attack_parameters, {}) end
    end
end
-- Pentapods also hurt with their legs (stomps): walk their engines too.
for _, p in pairs(data.raw["spider-unit"] or {}) do
    if p.attack_parameters then walk(p.attack_parameters, {}) end
    if p.spider_engine then walk(p.spider_engine, {}) end
end
