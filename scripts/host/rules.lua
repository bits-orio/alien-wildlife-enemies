-- What host mods ask of the wildlife, merged from every mod-data prototype
-- of data_type "awe-host-rules" (the data-stage half is
-- prototypes/damage_final.lua). Fields, all optional:
--   protected_types    entity types never damaged or targeted
--   protected_names    entity names never damaged or targeted
--   unharmed_prefixes  simple-entity prefixes immune to wildlife damage only
--   preferred_types    what to aim for first, in order
--   blocking_names     entities that make a tile closed (rock faces)
--   blocking_prefixes  the same by name prefix, resolved here once per load
--   director = false   the host runs its own raids: AWE's director stays off
--   storm_wraiths      lightning strikes may give birth to Arc Wraiths
-- Built from prototype data on first use, so every peer builds the same
-- table (no storage needed, nothing that changes during a game).
local rules = {}

local merged

-- What creatures wreck first when no host says otherwise: the working parts
-- of a factory (most are not military targets, so the engine alone would
-- walk past them).
local DEFAULT_PREFERRED = { "mining-drill", "assembling-machine", "furnace", "electric-pole", "transport-belt",
    "inserter", "lab", "ammo-turret", "electric-turret", "fluid-turret" }

local function add_unique(list, seen, v)
    if seen[v] then return end
    seen[v] = true
    list[#list + 1] = v
end

local function resolve_prefixes(prefixes, out, seen)
    if #prefixes == 0 then return end
    for name in pairs(prototypes.entity) do
        for _, p in pairs(prefixes) do
            if name:sub(1, #p) == p then add_unique(out, seen, name) break end
        end
    end
end

local function absorb(r, d, acc)
    r.any = true
    for _, t in pairs(d.preferred_types or {}) do add_unique(r.preferred, acc.pref, t) end
    for _, t in pairs(d.protected_types or {}) do r.protected_types[t] = true end
    for _, n in pairs(d.protected_names or {}) do r.protected_names[n] = true end
    for _, n in pairs(d.blocking_names or {}) do
        if prototypes.entity[n] then add_unique(r.blocking_names, acc.block, n) end
    end
    for _, p in pairs(d.blocking_prefixes or {}) do acc.prefixes[#acc.prefixes + 1] = p end
    if d.director == false then r.director = false end
    if d.storm_wraiths then r.storm_wraiths = true end
end

local function merge()
    local r = { any = false, preferred = {}, protected_types = {}, protected_names = {}, blocking_names = {},
        director = true, storm_wraiths = false }
    local acc = { pref = {}, block = {}, prefixes = {} }
    for _, md in pairs(prototypes.mod_data) do
        if md.data_type == "awe-host-rules" and type(md.data) == "table" then absorb(r, md.data, acc) end
    end
    resolve_prefixes(acc.prefixes, r.blocking_names, acc.block)
    table.sort(r.blocking_names)
    if #r.preferred == 0 then r.preferred = DEFAULT_PREFERRED end
    return r
end

function rules.get()
    merged = merged or merge()
    return merged
end

-- True when any host protects something (walls stay whole, targets skip them).
function rules.protects()
    local r = rules.get()
    return next(r.protected_types) ~= nil or next(r.protected_names) ~= nil
end

return rules
