-- Dev-only: the old (v3) Scrap Mimic as still pictures, so the HD lineups can
-- show old and new side by side after the switch. Uses the old sheets, which
-- stay in graphics/fulgora until the orchestrator removes them.
local SP = require("__alien-wildlife-enemies__.prototypes.fulgora_sprites")
local G = "__alien-wildlife-enemies__/graphics/fulgora/"
local SIZE = 1.25

local function frame(e, row, file)
    return { filename = G .. (file or e.files[1]), x = 0, y = row * e.height, width = e.width, height = e.height,
        shift = { e.shift[1] * SIZE, e.shift[2] * SIZE }, scale = e.scale * SIZE }
end

local run, dorm = SP.mimic_run, SP.mimic_dormant
local sh = frame(run.shadow, 6); sh.draw_as_shadow = true
local hs = frame(dorm.shadow, 0, dorm.shadow.variants[2]); hs.draw_as_shadow = true
local function ent(name, layers)
    return { type = "simple-entity", name = name, icon = "__core__/graphics/empty.png", icon_size = 1,
        flags = { "placeable-neutral", "placeable-off-grid" }, hidden = true,
        collision_box = { { -0.5, -0.5 }, { 0.5, 0.5 } }, selection_box = { { -0.5, -0.5 }, { 0.5, 0.5 } },
        render_layer = "object", picture = { layers = layers } }
end
data:extend({
    ent("awe-mimic-old-v3", { frame(run.color, 6), sh }),
    ent("awe-mimic-old-heap", { frame(dorm.color, 0, dorm.color.variants[2]), hs }),
})
