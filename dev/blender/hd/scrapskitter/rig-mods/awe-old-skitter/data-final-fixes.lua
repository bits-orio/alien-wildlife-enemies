-- Dev-only (rig comparison stills): "awe-scrap-skitter-old", the round-7 Scrap
-- Skitter drawn from its old sheets (graphics/fulgora/v3-skitter-*) at the old
-- size, so it can stand beside the HD one in the same frame.
local SP = require("__alien-wildlife-enemies__.prototypes.fulgora_sprites")
local G = "__alien-wildlife-enemies__/graphics/fulgora/"
local CUR = 1.35
local function rot(e, extra)
    local l = { filenames = {}, lines_per_file = e.lines_per_file, slice = e.line_length, line_length = e.line_length,
        width = e.width, height = e.height, shift = { e.shift[1] * CUR, e.shift[2] * CUR }, frame_count = e.frame_count,
        direction_count = e.direction_count, scale = e.scale * CUR }
    for i, f in pairs(e.files) do l.filenames[i] = G .. f end
    for k, v in pairs(extra or {}) do l[k] = v end
    return l
end
local set = SP.skitter_run
local u = table.deepcopy(data.raw.unit["awe-scrap-skitter-calm"])
u.name = "awe-scrap-skitter-old"
u.hidden = true
u.run_animation = { layers = {
    rot(set.color, { animation_speed = 1 }),
    rot(set.shadow, { animation_speed = 1, draw_as_shadow = true }),
    rot(set.glowcalm, { animation_speed = 1, draw_as_glow = true, blend_mode = "additive" }),
} }
u.attack_parameters.animation = u.run_animation
data:extend({ u })
