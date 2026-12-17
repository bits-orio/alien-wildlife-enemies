-- the Aquilo fauna's effects, all engine-side (trivial
-- smokes, particles, stickers and explosions fired from attack, death and
-- script triggers), so they cost no script time.
--   rings      awe-aquilo-ring-frost (ground-pound shockwave), -ring-small (bites, pops)
--   floor      awe-aquilo-rime-1..3 (hoarfrost patches that fade), awe-aquilo-snowpuff
--   sparkle    awe-aquilo-glitter (glow), awe-aquilo-glitter-violet
--   particles  awe-aquilo-ice-shard, awe-aquilo-rock-chip
--   sticker    awe-aquilo-chill (movement 0.45x, frost sparkle on the victim)
--   animations awe-aquilo-pulse, -snow, -mist, -column, -glitter-anim (for render objects)
--   sprites    awe-aquilo-cracks, -frostlock, -shadow
--   explosions awe-aquilo-crawler-bite, -crawler-shatter, -crawler-burrow,
--              -hulk-pound, -hulk-emerge, -hulk-death, -harrier-slash,
--              -harrier-arrive, -harrier-leave, -harrier-shatter
-- Textures: graphics/aquilo/fx/ (dev/blender/aquilo/fxgen.py).
if not mods["space-age"] then return {} end
local util = require("util")
local smoke_animations = require("__base__.prototypes.entity.smoke-animations")
local FS = require("prototypes.sounds")

local FX = "__alien-wildlife-enemies__/graphics/aquilo/fx/"
local CYAN = { 0.3, 0.92, 1.0 }
local VIOLET = { 0.62, 0.5, 1.0 }
local ICE = { 0.82, 0.95, 1.0 }

local function premul(c, a) return { c[1] * a, c[2] * a, c[3] * a, a } end

local function tint_all(t, color, seen)
    seen = seen or {}
    if type(t) ~= "table" or seen[t] then return end
    seen[t] = true
    if t.filename or t.filenames or t.stripes then t.tint = color end
    for _, v in pairs(t) do tint_all(v, color, seen) end
end

local protos = {}
local function add(p) protos[#protos + 1] = p end

-- ── floor rings and rime ───────────────────────────────────────────────────
local function ring(name, color, s0, s1, dur, layer)
    add({
        type = "trivial-smoke", name = name,
        animation = { filename = FX .. "ring.png", size = 256, frame_count = 1, scale = 0.5, blend_mode = "additive", draw_as_glow = true },
        color = color, start_scale = s0, end_scale = s1, duration = dur, fade_in_duration = 2,
        fade_away_duration = math.floor(dur * 0.65), affected_by_wind = false, cyclic = true,
        render_layer = layer or "lower-object-above-shadow", show_when_smoke_off = true,
    })
end
ring("awe-aquilo-ring-frost", premul(ICE, 0.95), 0.4, 2.9, 32)
ring("awe-aquilo-ring-violet", premul(VIOLET, 0.8), 0.3, 2.4, 26)
ring("awe-aquilo-ring-small", premul(CYAN, 0.85), 0.1, 0.55, 18)

-- hoarfrost patches: frames are variants (vanilla snow trick: a near-zero
-- animation speed and a random starting frame); they fade in, sit, fade out
for k, dur in pairs({ 60 * 14, 60 * 22, 60 * 40 }) do
    add({
        type = "trivial-smoke", name = "awe-aquilo-rime-" .. k,
        animation = { filename = FX .. "rime.png", width = 256, height = 256, frame_count = 4, line_length = 4,
            animation_speed = 0.0001, scale = 0.5 * (0.7 + 0.25 * k), flags = { "smoke" } },
        color = { 0.78, 0.9, 1.0, 0.9 }, start_scale = 0.8, end_scale = 1.05, duration = dur,
        fade_in_duration = 30, fade_away_duration = math.floor(dur * 0.5), spread_duration = 30,
        affected_by_wind = false, movement_slow_down_factor = 0, cyclic = true,
        render_layer = "decals", show_when_smoke_off = true,
    })
end

-- powder snow kicked up (vanilla smoke, white)
add({
    type = "trivial-smoke", name = "awe-aquilo-snowpuff",
    animation = smoke_animations.trivial_smoke_animation({ animation_speed = 0.3, scale = 0.7, tint = { 0.85, 0.92, 1.0, 0.75 } }),
    duration = 90, fade_in_duration = 4, fade_away_duration = 60, start_scale = 0.4, end_scale = 1.4,
    affected_by_wind = false, cyclic = true, movement_slow_down_factor = 0.95, render_layer = "smoke", show_when_smoke_off = true,
})

-- glitter: twinkling sparkles that drift down
local function glitter(name, color)
    add({
        type = "trivial-smoke", name = name,
        animation = { filename = FX .. "glitter.png", width = 64, height = 64, frame_count = 8, line_length = 8,
            animation_speed = 0.35, scale = 0.5, blend_mode = "additive", draw_as_glow = true },
        color = color, duration = 70, fade_in_duration = 6, fade_away_duration = 40,
        start_scale = 0.7, end_scale = 1.0, affected_by_wind = false, cyclic = true,
        movement_slow_down_factor = 0.96, render_layer = "air-object", show_when_smoke_off = true,
    })
end
glitter("awe-aquilo-glitter", premul(CYAN, 1))
glitter("awe-aquilo-glitter-violet", premul(VIOLET, 1))
glitter("awe-aquilo-glitter-white", premul(ICE, 1))

-- frost mist breathed off an angry creature's crystals (round 7)
add({
    type = "trivial-smoke", name = "awe-aquilo-frostmist",
    animation = smoke_animations.trivial_smoke_animation({ animation_speed = 0.35, scale = 0.45, tint = { 0.72, 0.78, 1.0, 0.6 } }),
    duration = 70, fade_in_duration = 4, fade_away_duration = 45, start_scale = 0.35, end_scale = 1.1,
    affected_by_wind = false, cyclic = true, movement_slow_down_factor = 0.94, render_layer = "smoke", show_when_smoke_off = true,
})

-- ── render-object art ──────────────────────────────────────────────────────
add({ type = "animation", name = "awe-aquilo-pulse", filename = FX .. "pulse.png", size = 128, frame_count = 8,
    line_length = 8, scale = 0.5, blend_mode = "additive", draw_as_glow = true })
add({ type = "animation", name = "awe-aquilo-snow", filename = FX .. "snow.png", size = 256, frame_count = 16,
    line_length = 4, scale = 0.5, draw_as_glow = true })
add({ type = "animation", name = "awe-aquilo-mist", filename = FX .. "mist.png", size = 256, frame_count = 16,
    line_length = 4, scale = 0.5 })
add({ type = "animation", name = "awe-aquilo-column", filename = FX .. "column.png", width = 128, height = 256, frame_count = 8,
    line_length = 8, scale = 0.5, blend_mode = "additive", draw_as_glow = true })
add({ type = "animation", name = "awe-aquilo-glitter-anim", filename = FX .. "glitter.png", width = 64, height = 64, frame_count = 8,
    line_length = 8, scale = 0.5, blend_mode = "additive", draw_as_glow = true })
add({ type = "sprite", name = "awe-aquilo-cracks", filename = FX .. "cracks.png", size = 256, scale = 0.5,
    blend_mode = "additive", draw_as_glow = true })
add({ type = "sprite", name = "awe-aquilo-frostlock", filename = FX .. "frostlock.png", size = 128, scale = 0.5 })
add({ type = "sprite", name = "awe-aquilo-shadow", filename = FX .. "shadow.png", size = 128, scale = 0.5, draw_as_shadow = true })

-- ── particles ──────────────────────────────────────────────────────────────
local function particle_copy(name, from, color)
    local src = data.raw["optimized-particle"][from]
    if not src then return false end
    local p = table.deepcopy(src)
    p.name = name
    tint_all(p.pictures, color)
    p.regular_trigger_effect = nil
    p.ended_on_ground_trigger_effect = nil
    add(p)
    return true
end
local have_shard = particle_copy("awe-aquilo-ice-shard", "glass-particle-small", { 0.75, 0.92, 1.0, 1 })
local have_chip = particle_copy("awe-aquilo-rock-chip", "big-rock-stone-particle-medium", { 0.22, 0.25, 0.3, 1 })
local have_block = particle_copy("awe-aquilo-ice-block", "big-rock-stone-particle-big", { 0.55, 0.78, 0.95, 1 })

local function particles(name, n, speed, vz, ok, height)
    if not ok then return nil end
    return {
        type = "create-particle", particle_name = name, repeat_count = n, repeat_count_deviation = math.floor(n / 3),
        initial_height = height or 0.2, initial_height_deviation = 0.15, speed_from_center = speed, speed_from_center_deviation = speed * 0.6,
        initial_vertical_speed = vz, initial_vertical_speed_deviation = vz * 0.5, offset_deviation = { { -0.3, -0.3 }, { 0.3, 0.3 } },
        frame_speed = 1, frame_speed_deviation = 0.3,
    }
end

local function smoke(name, n, opts)
    opts = opts or {}
    return {
        type = "create-trivial-smoke", smoke_name = name, repeat_count = n or 1,
        offset_deviation = opts.dev or { { -0.2, -0.2 }, { 0.2, 0.2 } }, offsets = opts.offsets,
        initial_height = opts.height or 0, speed = opts.speed, speed_from_center = opts.from_center or 0,
        speed_from_center_deviation = opts.from_center_dev or 0, probability = opts.probability,
        starting_frame_deviation = opts.frames or 10,
    }
end

local function list(...)
    local out = {}
    for _, v in pairs({ ... }) do if v then out[#out + 1] = v end end
    return out
end

local function explosion(name, effects, light, sound)
    add({
        type = "explosion", name = name, hidden = true, flags = { "not-on-map" },
        animations = util.empty_sprite(), light = light, sound = sound,
        light_intensity_factor_initial = 1, light_intensity_factor_final = 0, light_size_factor_initial = 0.6, light_size_factor_final = 1.2,
        created_effect = { type = "direct", action_delivery = { type = "instant", target_effects = effects } },
    })
end

-- ── the chill (crawler bite, harrier slash, ground-pound) ──────────────────
add({
    type = "sticker", name = "awe-aquilo-chill", flags = { "not-on-map" },
    duration_in_ticks = 180,
    target_movement_modifier_from = 0.35, target_movement_modifier_to = 0.8,
    vehicle_speed_modifier_from = 0.4, vehicle_speed_modifier_to = 0.85,
    vehicle_friction_modifier = 1.5,
    animation = { filename = FX .. "glitter.png", width = 64, height = 64, frame_count = 8, line_length = 8,
        animation_speed = 0.3, scale = 0.6, tint = premul(ICE, 0.9), blend_mode = "additive", draw_as_glow = true },
    render_layer = "object",
    single_particle = true,
})

local CHILL = { type = "create-sticker", sticker = "awe-aquilo-chill", show_in_tooltip = true }

-- ── crawler ────────────────────────────────────────────────────────────────
explosion("awe-aquilo-crawler-bite", list(
    particles("awe-aquilo-ice-shard", 4, 0.03, 0.04, have_shard),
    smoke("awe-aquilo-glitter", 2, { height = 0.3, from_center = 0.01 })
))
explosion("awe-aquilo-crawler-shatter", list(
    particles("awe-aquilo-ice-shard", 22, 0.06, 0.08, have_shard),
    particles("awe-aquilo-rock-chip", 6, 0.04, 0.06, have_chip),
    smoke("awe-aquilo-glitter-white", 5, { height = 0.4, from_center = 0.03, from_center_dev = 0.02, dev = { { -0.4, -0.4 }, { 0.4, 0.4 } } }),
    smoke("awe-aquilo-glitter", 4, { height = 0.2, from_center = 0.02, dev = { { -0.3, -0.3 }, { 0.3, 0.3 } } }),
    smoke("awe-aquilo-ring-small", 1, { dev = { { 0, 0 }, { 0, 0 } } }),
    smoke("awe-aquilo-snowpuff", 2, { from_center = 0.01, dev = { { -0.3, -0.3 }, { 0.3, 0.3 } } })
), { intensity = 0.8, size = 5, color = { 0.5, 0.95, 1 } })
explosion("awe-aquilo-crawler-burrow", list(
    particles("awe-aquilo-rock-chip", 6, 0.05, 0.07, have_chip),
    particles("awe-aquilo-ice-shard", 6, 0.04, 0.06, have_shard),
    smoke("awe-aquilo-snowpuff", 3, { from_center = 0.015, dev = { { -0.4, -0.4 }, { 0.4, 0.4 } } })
))

-- ── hulk ───────────────────────────────────────────────────────────────────
-- The ground-pound's look (the damage, chill and frost-lock trigger ride on
-- the attack itself, see POUND below: an explosion's own triggers have no
-- force, so "enemy" would match nothing).
explosion("awe-aquilo-hulk-pound", list(
    smoke("awe-aquilo-ring-frost", 1, { dev = { { 0, 0 }, { 0, 0 } } }),
    smoke("awe-aquilo-ring-violet", 1, { dev = { { 0, 0 }, { 0, 0 } } }),
    data.raw["trivial-smoke"]["stomper-stomp"] and smoke("stomper-stomp", 1, { dev = { { 0, 0 }, { 0, 0 } } }) or nil,
    smoke("awe-aquilo-rime-2", 4, { dev = { { -2.2, -2.2 }, { 2.2, 2.2 } }, frames = 4 }),
    smoke("awe-aquilo-snowpuff", 10, { from_center = 0.06, from_center_dev = 0.03, dev = { { -1, -1 }, { 1, 1 } } }),
    smoke("awe-aquilo-glitter-violet", 8, { height = 0.5, from_center = 0.08, from_center_dev = 0.04, dev = { { -1.5, -1.5 }, { 1.5, 1.5 } } }),
    particles("awe-aquilo-ice-shard", 40, 0.12, 0.1, have_shard),
    particles("awe-aquilo-ice-block", 6, 0.06, 0.12, have_block),
    particles("awe-aquilo-rock-chip", 10, 0.08, 0.1, have_chip)
), { intensity = 1.0, size = 16, color = { 0.6, 0.5, 1 } }, FS.glacierhulk.attack)

-- Target effects of the hulk's attack: everything in 5 tiles of the slam but
-- walls, supports and rock takes awe-wildlife damage and the chill; the script
-- trigger lets scripts/creatures/aquilo_hulk.lua frost-lock machines in the ring.
local function POUND(damage)
    return {
        { type = "create-entity", entity_name = "awe-aquilo-hulk-pound" },
        { type = "nested-result", action = { type = "area", radius = 5, force = "enemy",
            action_delivery = { type = "instant", target_effects = {
                { type = "damage", damage = { amount = damage, type = "awe-wildlife" } },
                CHILL,
            } } } },
        { type = "script", effect_id = "awe-aquilo-pound" },
    }
end

explosion("awe-aquilo-hulk-emerge", list(
    particles("awe-aquilo-ice-block", 16, 0.1, 0.14, have_block),
    particles("awe-aquilo-rock-chip", 24, 0.1, 0.13, have_chip),
    particles("awe-aquilo-ice-shard", 40, 0.12, 0.12, have_shard),
    smoke("awe-aquilo-snowpuff", 16, { from_center = 0.05, from_center_dev = 0.03, dev = { { -1.5, -1.5 }, { 1.5, 1.5 } } }),
    smoke("awe-aquilo-ring-frost", 1, { dev = { { 0, 0 }, { 0, 0 } } }),
    smoke("awe-aquilo-glitter-white", 10, { height = 1, from_center = 0.05, dev = { { -1.2, -1.2 }, { 1.2, 1.2 } } })
), { intensity = 1.0, size = 14, color = { 0.45, 0.9, 1 } }, FS.glacierhulk.aggro)
explosion("awe-aquilo-hulk-death", list(
    particles("awe-aquilo-ice-block", 22, 0.08, 0.12, have_block),
    particles("awe-aquilo-ice-shard", 60, 0.1, 0.12, have_shard, 1.5),
    particles("awe-aquilo-rock-chip", 20, 0.08, 0.1, have_chip, 1.0),
    smoke("awe-aquilo-snowpuff", 18, { height = 0.5, from_center = 0.04, from_center_dev = 0.03, dev = { { -1.8, -1.8 }, { 1.8, 1.8 } } }),
    smoke("awe-aquilo-glitter-white", 16, { height = 1.5, from_center = 0.05, from_center_dev = 0.03, dev = { { -1.5, -1.5 }, { 1.5, 1.5 } } }),
    smoke("awe-aquilo-glitter", 10, { height = 1.2, from_center = 0.04, dev = { { -1.2, -1.2 }, { 1.2, 1.2 } } }),
    smoke("awe-aquilo-ring-frost", 1, { dev = { { 0, 0 }, { 0, 0 } } }),
    smoke("awe-aquilo-rime-3", 3, { dev = { { -1.5, -1.5 }, { 1.5, 1.5 } }, frames = 4 })
), { intensity = 1.4, size = 28, color = { 0.5, 0.92, 1 } })

-- ── harrier ────────────────────────────────────────────────────────────────
explosion("awe-aquilo-harrier-slash", list(
    particles("awe-aquilo-ice-shard", 10, 0.06, 0.05, have_shard, 0.8),
    smoke("awe-aquilo-glitter-violet", 4, { height = 0.8, from_center = 0.03, dev = { { -0.4, -0.4 }, { 0.4, 0.4 } } }),
    smoke("awe-aquilo-ring-small", 1, { dev = { { 0, 0 }, { 0, 0 } } })
))
explosion("awe-aquilo-harrier-arrive", list(
    smoke("awe-aquilo-glitter-white", 10, { height = 2.5, speed = { 0, 0.03 }, dev = { { -0.8, -0.8 }, { 0.8, 0.8 } } }),
    smoke("awe-aquilo-glitter", 6, { height = 1.8, from_center = 0.03, dev = { { -0.6, -0.6 }, { 0.6, 0.6 } } }),
    smoke("awe-aquilo-snowpuff", 3, { from_center = 0.02, dev = { { -0.6, -0.6 }, { 0.6, 0.6 } } })
), { intensity = 0.5, size = 6, color = { 0.5, 0.95, 1 } })
explosion("awe-aquilo-harrier-leave", list(
    smoke("awe-aquilo-glitter", 10, { height = 2.0, speed = { 0, -0.04 }, dev = { { -0.7, -0.7 }, { 0.7, 0.7 } } }),
    smoke("awe-aquilo-glitter-white", 6, { height = 2.6, speed = { 0, -0.03 }, dev = { { -0.6, -0.6 }, { 0.6, 0.6 } } })
))
explosion("awe-aquilo-harrier-shatter", list(
    particles("awe-aquilo-ice-shard", 30, 0.07, 0.04, have_shard, 1.6),
    smoke("awe-aquilo-glitter-white", 10, { height = 1.6, from_center = 0.04, from_center_dev = 0.02, dev = { { -0.8, -0.8 }, { 0.8, 0.8 } } }),
    smoke("awe-aquilo-glitter", 6, { height = 1.2, from_center = 0.03, dev = { { -0.6, -0.6 }, { 0.6, 0.6 } } }),
    smoke("awe-aquilo-ring-small", 1, { dev = { { 0, 0 }, { 0, 0 } } })
), { intensity = 0.9, size = 7, color = { 0.55, 0.95, 1 } })

data:extend(protos)

-- Round 7: the anger shows. Source effects of a mad (hunting) creature's
-- every attack: frost mist and violet glints bursting off its crystals.
-- height: where its crystals are (tiles above the ground point).
local function MAD_BURST(height, n)
    return {
        smoke("awe-aquilo-glitter-violet", n or 3, { height = height, from_center = 0.03, from_center_dev = 0.02, dev = { { -0.3, -0.3 }, { 0.3, 0.3 } } }),
        smoke("awe-aquilo-frostmist", 2, { height = height * 0.8, from_center = 0.015, dev = { { -0.25, -0.25 }, { 0.25, 0.25 } } }),
    }
end

return {
    CYAN = CYAN, VIOLET = VIOLET, ICE = ICE, CHILL = CHILL, POUND = POUND, MAD_BURST = MAD_BURST,
    premul = premul,
}
