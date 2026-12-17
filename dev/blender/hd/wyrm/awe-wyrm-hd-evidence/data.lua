-- The pre-HD wyrm's sheets (still in graphics/wyrm/) as "awe-wyrm-old-*"
-- animations, for side-by-side stills. Geometry from prototypes/wyrm_sheets.lua.
local SHEETS = require("__alien-wildlife-enemies__.prototypes.wyrm_sheets")
local G = "__alien-wildlife-enemies__/graphics/wyrm/"
local out = {}
for part, f in pairs(SHEETS) do
    local function anim(name, file, w, h, n, scale, shift, extra)
        local a = { type = "animation", name = name, filename = G .. file, width = w, height = h, frame_count = n,
            line_length = f.line_length, scale = scale, shift = shift, animation_speed = 1 }
        for k, v in pairs(extra or {}) do a[k] = v end
        out[#out + 1] = a
    end
    local suf = f.poses > 1 and "-0" or ""
    anim("awe-wyrm-old-" .. part, part .. suf .. ".png", f.width, f.height, f.dirs, 0.5, f.shift)
    anim("awe-wyrm-old-" .. part .. "-glow", part .. suf .. "-glow.png", f.glow_width, f.glow_height, f.dirs, f.glow_scale, f.shift,
        { blend_mode = "additive", draw_as_glow = true })
    anim("awe-wyrm-old-" .. part .. "-shadow", part .. "-shadow.png", f.shadow_width, f.shadow_height, f.shadow_dirs, 1, f.shadow_shift,
        { draw_as_shadow = true })
end
data:extend(out)
