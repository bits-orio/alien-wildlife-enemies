-- Prototype files, one line each. The creature files need Space Age (they
-- return early without it); the dual mode for games without it comes later.
local FILES = {
    "sounds",
    "damage",
    "wyrm",
    "gleba",
    "fulgora",
    "cinder",
    "aquilo",
    "names",
}
for _, f in pairs(FILES) do require("prototypes." .. f) end
