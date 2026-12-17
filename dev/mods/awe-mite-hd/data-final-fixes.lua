-- "awe-old-cinder-mite": the calm Cinder Mite drawn with the pre-HD sheets
-- (graphics/cinder/mite-*.png, prototypes/cinder_sprites.lua), for side-by-
-- side stills. Behaviour is the calm mite's.
local S = require("old_mite_sprites")
local G = "__alien-wildlife-enemies__/graphics/cinder/"
local calm = data.raw.unit["awe-cinder-mite-calm"]
if not (calm and S.mite_run) then return end

local function sheet(m, extra)
    local t = { width = m.width, height = m.height, line_length = m.line_length, direction_count = m.direction_count,
        shift = m.shift, scale = m.scale, usage = "enemy", frame_count = m.frame_count }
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

local old = table.deepcopy(calm)
old.name = "awe-old-cinder-mite"
old.hidden = true
old.hidden_in_factoriopedia = true
old.run_animation = { layers = {
    sheet(S.mite_run, { animation_speed = 1 }),
    sheet(S.mite_run_glowcalm, { animation_speed = 1, draw_as_glow = true, blend_mode = "additive" }),
    sheet(S.mite_run_shadow, { animation_speed = 1, draw_as_shadow = true }),
} }
old.attack_parameters.animation = { layers = {
    sheet(S.mite_attack, { animation_speed = 0.42 }),
    sheet(S.mite_attack_shadow, { animation_speed = 0.42, draw_as_shadow = true }),
} }
data:extend({ old })
