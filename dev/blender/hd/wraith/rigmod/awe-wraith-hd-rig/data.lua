-- The OLD round-3 wraith look (graphics/fulgora/v3-wraith-run-*), one plain
-- animation per direction, drawn with rendering.draw_animation for the
-- old-against-new lineup. Numbers from prototypes/fulgora_sprites.lua as it
-- was before the HD round (size multiplier 1.3).
local G = "__alien-wildlife-enemies__/graphics/fulgora/"
local k = 1.3
local out = {}
for d = 0, 15 do
    out[#out + 1] = {
        type = "animation", name = "awe-old-wraith-" .. d,
        layers = {
            { filename = G .. "v3-wraith-run-shadow-1.png", width = 72, height = 50, y = d * 50, line_length = 16, frame_count = 16,
              scale = 1.0 * k, shift = { 0.5547 * k, 0.1344 * k }, draw_as_shadow = true, animation_speed = 0.5 },
            { filename = G .. "v3-wraith-run-color-1.png", width = 136, height = 220, y = d * 220, line_length = 16, frame_count = 16,
              scale = 0.5 * k, shift = { 0, -1.0375 * k }, animation_speed = 0.5 },
            { filename = G .. "v3-wraith-run-glow-1.png", width = 67, height = 111, y = d * 111, line_length = 16, frame_count = 16,
              scale = 1.0 * k, shift = { 0, -1.0219 * k }, draw_as_glow = true, blend_mode = "additive", animation_speed = 0.5 },
        },
    }
end
data:extend(out)
