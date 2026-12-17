-- HD Rime Crawler (detail round; dev/blender/hd/rimecrawler/, HD-SPEC.md).
-- Builds the crawler's animation layers and its corpse from the generated
-- sheet geometry (rimecrawler_sheets.lua), so prototypes/aquilo.lua only
-- calls these functions from its crawler block:
--   SC.anim(key, mood, speed, glow_tint)  key "run" | "attack"; mood "calm" | "hunt"
--   SC.corpse(name, opts)                 the corpse prototype (opts as aquilo.lua's corpse())
--   SC.distance_per_frame                 tiles per run frame (the legs' stride)
-- Calm and hunting twins share the colour and shadow sheets; each has its own
-- glow sheet (calm: the crystals' inner light; hunting: brighter, with glints
-- bursting off the crystals on the bite), tinted by aquilo.lua.
local ok, S = pcall(require, "prototypes.hd.rimecrawler_sheets")
if not ok or type(S) ~= "table" then S = {} end
local D = "__alien-wildlife-enemies__/graphics/hd/rimecrawler/"
-- M.run is nil until the sheets exist: aquilo.lua then keeps the old crawler
local M = { sheets = S, run = S.run }

local function sheet(m, extra)
    local t = { width = m.width, height = m.height, line_length = m.line_length, direction_count = m.direction_count,
        shift = m.shift, scale = m.scale, surface = "aquilo", usage = "enemy" }
    if m.frame_count and m.frame_count > 1 then t.frame_count = m.frame_count end
    if #m.filenames > 1 then
        t.filenames = {}
        for i, f in pairs(m.filenames) do t.filenames[i] = D .. f end
        t.lines_per_file = m.lines_per_file
    else
        t.filename = D .. m.filenames[1]
    end
    for k, v in pairs(extra or {}) do t[k] = v end
    return t
end

function M.anim(key, mood, speed, glow_tint)
    local layers = { sheet(S[key], { animation_speed = speed }) }
    local g = S[key .. (mood == "hunt" and "_glow" or "_glowcalm")]
    if g and glow_tint then
        layers[#layers + 1] = sheet(g, { animation_speed = speed, draw_as_glow = true, blend_mode = "additive", tint = glow_tint })
    end
    if S[key .. "_shadow"] then
        layers[#layers + 1] = sheet(S[key .. "_shadow"], { animation_speed = speed, draw_as_shadow = true })
    end
    return { layers = layers }
end

-- one run cycle (frame_count frames) covers S.stride tiles
M.distance_per_frame = S.run and S.stride / S.run.frame_count or nil

function M.corpse(name, opts)
    local layers = { sheet(S.corpse, { animation_speed = 1 }) }
    if S.corpse_shadow then layers[#layers + 1] = sheet(S.corpse_shadow, { animation_speed = 1, draw_as_shadow = true }) end
    return {
        type = "corpse", name = name, icon = opts.icon, hidden = true,
        flags = { "placeable-neutral", "placeable-off-grid", "not-on-map" },
        selection_box = opts.box, selectable_in_game = false,
        time_before_removed = opts.ttl, subgroup = "corpses", order = "c[corpse]-d[" .. name .. "]",
        final_render_layer = "lower-object-above-shadow",
        animation = { layers = layers },
        ground_patch = opts.patch and { filename = "__alien-wildlife-enemies__/graphics/aquilo/fx/rime.png", width = 256, height = 256,
            frame_count = 1, scale = opts.patch, tint = { 0.75, 0.88, 1.0, 0.85 } } or nil,
        ground_patch_fade_out_start = opts.patch and math.floor(opts.ttl * 0.6) or nil,
        ground_patch_fade_out_duration = opts.patch and math.floor(opts.ttl * 0.3) or nil,
    }
end

return M
