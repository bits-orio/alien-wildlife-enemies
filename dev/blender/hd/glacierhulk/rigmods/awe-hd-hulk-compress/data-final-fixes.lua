-- Every sprite layer drawn from graphics/hd/glacierhulk/ gets "always-compressed"
-- (BC3 in video memory, about a quarter of RGBA).
local n = 0
local function uses_hd(t)
    local f = t.filename or (t.filenames and t.filenames[1])
    return type(f) == "string" and f:find("/graphics/hd/glacierhulk/", 1, true)
end
local function walk(t, seen)
    if type(t) ~= "table" or seen[t] then return end
    seen[t] = true
    if uses_hd(t) then
        t.flags = t.flags or {}
        table.insert(t.flags, "always-compressed")
        n = n + 1
    end
    for _, v in pairs(t) do walk(v, seen) end
end
for _, kind in pairs({ "unit", "corpse" }) do
    for name, p in pairs(data.raw[kind] or {}) do
        if name:find("glacier-hulk", 1, true) then walk(p, {}) end
    end
end
log("AWE_HD_COMPRESS layers " .. n)
