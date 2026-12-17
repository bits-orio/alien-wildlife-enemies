-- The old (pre-HD) Emberwing as its own unit, drawn from the old sheets in
-- graphics/cinder (prototypes/cinder_sprites.lua), for side-by-side stills.
local S = require("__alien-wildlife-enemies__.prototypes.cinder_sprites")
local G = "__alien-wildlife-enemies__/graphics/cinder/"
local base = data.raw.unit["awe-emberwing-calm"]
if not (base and S.emberwing_run) then return end

local function sheet(m, extra)
    local t = { width = m.width, height = m.height, line_length = m.line_length, direction_count = m.direction_count,
        shift = m.shift, scale = m.scale, frame_count = m.frame_count, usage = "enemy" }
    if #m.filenames > 1 then
        t.filenames = {}
        for i, f in pairs(m.filenames) do t.filenames[i] = G .. f end
        t.lines_per_file = m.lines_per_file
    else
        t.filename = G .. m.filenames[1]
    end
    for k, v in pairs(extra or {}) do t[k] = v end
    return t
end

local old = table.deepcopy(base)
old.name = "awe-ew-old"
old.hidden = true
old.run_animation = { layers = {
    sheet(S.emberwing_run),
    sheet(S.emberwing_run_glowcalm, { draw_as_glow = true, blend_mode = "additive" }),
    sheet(S.emberwing_run_shadow, { draw_as_shadow = true }),
} }
local H0 = S.emberwing_height or 1.4
old.selection_box = { { -0.7, -H0 - 0.5 }, { 0.7, -H0 + 0.45 } }
old.light = { intensity = 0.3, size = 3.5, color = { 1.0, 0.3, 0.06 }, shift = { 0, -H0 }, minimum_darkness = 0.2 }
data:extend({ old })
