-- The old (round 6) Glacier Hulk, drawn from its old sheets as the game drew
-- them, as a separate unit "awe-hd-old-glacier-hulk" for side-by-side stills.
local OLD = require("__alien-wildlife-enemies__/prototypes/aquilo_sprites_hulk")
local G = "__alien-wildlife-enemies__/graphics/aquilo/hulk/"
local function sheet(m, extra)
    local t = { width = m.width, height = m.height, line_length = m.line_length, direction_count = m.direction_count,
        shift = m.shift, scale = m.scale, frame_count = m.frame_count }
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
local base = data.raw.unit["awe-glacier-hulk-calm-2"]
if base and OLD.run then
    local u = table.deepcopy(base)
    u.name = "awe-hd-old-glacier-hulk"
    u.run_animation = { layers = {
        sheet(OLD.run),
        sheet(OLD.run_glow, { draw_as_glow = true, blend_mode = "additive", tint = { 0.25 * 0.7, 0.85 * 0.7, 0.7, 0.7 } }),
        sheet(OLD.run_shadow, { draw_as_shadow = true }) } }
    u.localised_name = "old Glacier Hulk (round 6)"
    data:extend({ u })
end
