-- the Gleba fauna's effects, all engine-side (trivial
-- smokes, particles and explosions fired from leg, attack and death
-- triggers), so they cost no script time.
--   rings     awe-gleba-ripple-teal (calm footfall), awe-gleba-ring-magenta
--             (stomp shockwave), awe-gleba-ring-pink (skitterer pop)
--   spores    awe-gleba-spore-teal / -pink (glowing puffs, rise and fade)
--   particles awe-gleba-mud-particle, awe-gleba-chitin-particle
--   explosions awe-gleba-footfall, awe-gleba-stomp, awe-gleba-spore-blast,
--             awe-gleba-emerge, awe-gleba-burrow, awe-gleba-stalker-death,
--             awe-gleba-leg-die, awe-gleba-skitterer-pop
-- Returns the trigger lists the creature prototypes use.
if not mods["space-age"] then return {} end
local util = require("util")
local smoke_animations = require("__base__.prototypes.entity.smoke-animations")

local FX = "__alien-wildlife-enemies__/graphics/gleba/fx/"
local TEAL = { 0.24, 1.0, 0.85 }
local MAGENTA = { 1.0, 0.24, 0.66 }
local PINK = { 1.0, 0.36, 0.72 }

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

-- ── rings ──────────────────────────────────────────────────────────────────
local function ring(name, file, color, s0, s1, dur, layer)
    add({
        type = "trivial-smoke", name = name,
        animation = { filename = FX .. file, size = 256, frame_count = 1, scale = 0.5, blend_mode = "additive", draw_as_glow = true },
        color = color, start_scale = s0, end_scale = s1, duration = dur, fade_in_duration = 2,
        fade_away_duration = math.floor(dur * 0.7), affected_by_wind = false, cyclic = true,
        render_layer = layer or "lower-object-above-shadow", show_when_smoke_off = true,
    })
end
ring("awe-gleba-ripple-teal", "ripple.png", premul(TEAL, 0.95), 0.3, 1.3, 50, "decals")
ring("awe-gleba-ring-magenta", "ring.png", premul(MAGENTA, 0.9), 0.3, 1.9, 34)
ring("awe-gleba-ring-dust", "ring.png", { 0.55, 0.48, 0.38, 0.7 }, 0.2, 1.0, 26)
ring("awe-gleba-ring-pink", "ring.png", premul(PINK, 0.9), 0.1, 0.55, 20)

-- a breathing glow (the warning in the rock wall where a stalker will come out)
add({ type = "animation", name = "awe-gleba-pulse", filename = FX .. "pulse.png", size = 128, frame_count = 8,
    line_length = 8, scale = 0.5, blend_mode = "additive", draw_as_glow = true })

-- ── spores: glowing puffs that drift up and fade ───────────────────────────
local function spore(name, color, scale, dur)
    local anim = smoke_animations.trivial_smoke_animation({ animation_speed = 0.4, scale = scale, tint = color })
    local glow = smoke_animations.trivial_smoke_animation({ animation_speed = 0.4, scale = scale, tint = color })
    tint_all(glow, color)
    add({
        type = "trivial-smoke", name = name, animation = anim, glow_animation = glow,
        glow_fade_away_duration = math.floor(dur * 0.6),
        duration = dur, fade_in_duration = 8, fade_away_duration = math.floor(dur * 0.6),
        start_scale = 0.35, end_scale = 1.1, affected_by_wind = false, cyclic = true,
        movement_slow_down_factor = 0.985, render_layer = "smoke", show_when_smoke_off = true,
    })
end
spore("awe-gleba-spore-teal", premul(TEAL, 0.45), 0.5, 140)
spore("awe-gleba-spore-pink", premul(MAGENTA, 0.6), 0.6, 110)
spore("awe-gleba-spore-billow", premul(TEAL, 0.55), 1.3, 260)

-- ── particles ──────────────────────────────────────────────────────────────
local function particle_copy(name, from, color)
    local src = data.raw["optimized-particle"][from]
    if not src then return false end
    local p = table.deepcopy(src)
    p.name = name
    tint_all(p.pictures, color)
    add(p)
    return true
end
local have_mud = particle_copy("awe-gleba-mud-particle", "gleba-blood-particle", { 0.22, 0.24, 0.12, 1 })
local have_chitin = particle_copy("awe-gleba-chitin-particle", "big-rock-stone-particle-small", { 0.38, 0.2, 0.34, 1 })
local have_goo = particle_copy("awe-gleba-goo-particle", "gleba-blood-particle", { 1.0, 0.45, 0.8, 1 })

local function particles(name, n, speed, vz, ok)
    if not ok then return nil end
    return {
        type = "create-particle", particle_name = name, repeat_count = n, repeat_count_deviation = math.floor(n / 3),
        initial_height = 0.1, initial_height_deviation = 0.1, speed_from_center = speed, speed_from_center_deviation = speed * 0.6,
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
        starting_frame_deviation = 10,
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

local FS = require("prototypes.sounds")

-- calm footfall: a mud splash and a faint teal ripple
explosion("awe-gleba-footfall", list(
    particles("awe-gleba-mud-particle", 6, 0.03, 0.05, have_mud),
    smoke("awe-gleba-ripple-teal", 1, { dev = { { 0, 0 }, { 0, 0 } } })
), { intensity = 0.35, size = 4, color = { 0.25, 1, 0.8 } })
-- hunting stomp: shockwave, dust, vanilla smash, mud burst, magenta flash
explosion("awe-gleba-stomp", list(
    particles("awe-gleba-mud-particle", 16, 0.07, 0.09, have_mud),
    particles("awe-gleba-chitin-particle", 5, 0.05, 0.08, have_chitin),
    smoke("awe-gleba-ring-magenta", 1, { dev = { { 0, 0 }, { 0, 0 } } }),
    smoke("awe-gleba-ring-dust", 1, { dev = { { 0, 0 }, { 0, 0 } } }),
    data.raw["trivial-smoke"]["stomper-stomp"] and smoke("stomper-stomp", 1, { dev = { { 0, 0 }, { 0, 0 } }, offsets = { { 0, 0.3 } } }) or nil,
    smoke("awe-gleba-spore-pink", 2, { height = 0.3, from_center = 0.02, from_center_dev = 0.01 })
), { intensity = 0.7, size = 9, color = { 1, 0.3, 0.7 } })
-- the stalker's attack at its target: a spore blast
explosion("awe-gleba-spore-blast", list(
    smoke("awe-gleba-spore-pink", 6, { height = 0.4, from_center = 0.035, from_center_dev = 0.02, dev = { { -0.6, -0.6 }, { 0.6, 0.6 } } }),
    smoke("awe-gleba-ring-magenta", 1, { dev = { { 0, 0 }, { 0, 0 } } }),
    particles("awe-gleba-goo-particle", 12, 0.06, 0.08, have_goo)
), { intensity = 0.9, size = 12, color = { 1, 0.3, 0.7 } })
-- out of the rock: rock chips, mud, dust ring, a spore cloud
explosion("awe-gleba-emerge", list(
    particles("big-rock-stone-particle-medium", 14, 0.08, 0.1, data.raw["optimized-particle"]["big-rock-stone-particle-medium"] ~= nil),
    particles("awe-gleba-mud-particle", 24, 0.08, 0.1, have_mud),
    smoke("awe-gleba-ring-dust", 2, { dev = { { -0.5, -0.5 }, { 0.5, 0.5 } } }),
    smoke("awe-gleba-spore-teal", 6, { height = 0.6, from_center = 0.03, from_center_dev = 0.02, dev = { { -1, -1 }, { 1, 1 } } })
), { intensity = 0.6, size = 10, color = { 0.3, 1, 0.8 } }, FS.stalker and FS.stalker.aggro or nil)
explosion("awe-gleba-burrow", list(
    particles("big-rock-stone-particle-small", 8, 0.06, 0.08, data.raw["optimized-particle"]["big-rock-stone-particle-small"] ~= nil),
    particles("awe-gleba-mud-particle", 10, 0.06, 0.08, have_mud),
    smoke("awe-gleba-ring-dust", 1, { dev = { { 0, 0 }, { 0, 0 } } })
))
-- death: a spore cloud billows from the crown, ichor, a flash that dies
explosion("awe-gleba-stalker-death", list(
    data.raw.explosion["gleba-blood-explosion-huge"] and { type = "create-entity", entity_name = "gleba-blood-explosion-huge" } or nil,
    smoke("awe-gleba-spore-billow", 9, { height = 1.8, from_center = 0.025, from_center_dev = 0.015, dev = { { -1.4, -1.4 }, { 1.4, 1.4 } } }),
    smoke("awe-gleba-spore-teal", 16, { height = 1.4, from_center = 0.05, from_center_dev = 0.03, dev = { { -1.2, -1.2 }, { 1.2, 1.2 } } }),
    smoke("awe-gleba-spore-pink", 6, { height = 1.2, from_center = 0.04, from_center_dev = 0.02, dev = { { -1, -1 }, { 1, 1 } } }),
    smoke("awe-gleba-ring-magenta", 1, { dev = { { 0, 0 }, { 0, 0 } } }),
    smoke("awe-gleba-ripple-teal", 3, { dev = { { -1.5, -1.5 }, { 1.5, 1.5 } } }),
    particles("awe-gleba-chitin-particle", 30, 0.08, 0.12, have_chitin),
    particles("awe-gleba-goo-particle", 20, 0.07, 0.1, have_goo)
), { intensity = 1.2, size = 26, color = { 0.35, 1, 0.85 } })
explosion("awe-gleba-leg-die", list(
    particles("awe-gleba-chitin-particle", 4, 0.03, 0.05, have_chitin),
    data.raw.explosion["gleba-blood-explosion-small"] and { type = "create-entity", entity_name = "gleba-blood-explosion-small" } or nil
))
-- skitterer death: the lantern bladder pops
explosion("awe-gleba-skitterer-pop", list(
    particles("awe-gleba-goo-particle", 14, 0.05, 0.07, have_goo),
    smoke("awe-gleba-ring-pink", 1, { dev = { { 0, 0 }, { 0, 0 } } }),
    smoke("awe-gleba-spore-pink", 2, { height = 0.2, from_center = 0.015 })
), { intensity = 0.8, size = 5, color = { 1, 0.35, 0.75 } })

data:extend(protos)

-- trigger lists for the creature prototypes
return {
    footfall = { { type = "create-entity", entity_name = "awe-gleba-footfall" } },
    stomp = { { type = "create-entity", entity_name = "awe-gleba-stomp" } },
    TEAL = TEAL, MAGENTA = MAGENTA, PINK = PINK,
}
