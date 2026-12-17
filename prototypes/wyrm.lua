-- the Magma Wyrm's art, effects, sounds and hitbox.
--
-- The wyrm is not an entity: scripts/crosser.lua draws it with render
-- objects targeted at one invisible hitbox per segment. Every segment type
-- is an AnimationPrototype whose frames are its directions (frame d faces
-- orientation d/dirs, clockwise from north), picked with animation_frame at
-- animation_speed 0; the head has one per mandible pose. Each has an
-- additive glow twin (tinted by script: amber calm, lava red hunting) and a
-- draw_as_shadow twin. HD round: sheets from dev/blender/hd/wyrm/wyrm_hd.py
-- + wyrm_hd_post.py (geometry in prototypes/hd/wyrm.lua: colour 128 px per
-- tile at scale 0.25, glow and shadow 64 px per tile at scale 0.5), plus
-- the rubble rim at the holes (crosser spec.arch); effect sprites from
-- dev/blender/wyrm/wyrm_fx.py.
--
-- Damage is prototype work, not script work: bites are explosions whose
-- area trigger deals "awe-wildlife" damage to forces the enemy attacks (no
-- rocks: neutral), which walls, gates and supports resist completely.
if not mods["space-age"] then return end

local FS = require("prototypes.sounds")
local SHEETS = require("prototypes.hd.wyrm")
local G = "__alien-wildlife-enemies__/graphics/wyrm/"   -- effects (plumes, cracks, drips)
local HG = SHEETS.dir                                    -- the HD segment sheets

local protos = {}
local function add(p) protos[#protos + 1] = p end

-- ── segment sprites ────────────────────────────────────────────────────────
for part, f in pairs(SHEETS) do if type(f) == "table" and f.dirs then
    local function anim(name, file, extra)
        local a = {
            type = "animation", name = name, filename = HG .. file,
            width = f.width, height = f.height, frame_count = f.dirs, line_length = f.line_length,
            scale = f.scale or 0.5, shift = f.shift, animation_speed = 1,
        }
        for k, v in pairs(extra or {}) do a[k] = v end
        add(a)
    end
    local function glow(name, file)
        add({
            type = "animation", name = name, filename = HG .. file,
            width = f.glow_width, height = f.glow_height, frame_count = f.dirs, line_length = f.line_length,
            scale = f.glow_scale or 1, shift = f.shift, animation_speed = 1, blend_mode = "additive", draw_as_glow = true,
        })
    end
    if f.poses > 1 then
        for p = 0, f.poses - 1 do
            anim("awe-wyrm-" .. part .. "-" .. p, part .. "-" .. p .. ".png")
            glow("awe-wyrm-" .. part .. "-" .. p .. "-glow", part .. "-" .. p .. "-glow.png")
        end
    else
        anim("awe-wyrm-" .. part, part .. ".png")
        glow("awe-wyrm-" .. part .. "-glow", part .. "-glow.png")
    end
    add({
        type = "animation", name = "awe-wyrm-" .. part .. "-shadow", filename = HG .. part .. "-shadow.png",
        width = f.shadow_width, height = f.shadow_height, frame_count = f.shadow_dirs or f.dirs, line_length = f.line_length,
        scale = f.shadow_scale or 1, shift = f.shadow_shift, draw_as_shadow = true, animation_speed = 1,
    })
end end

-- the rubble rim at the holes (crosser spec.arch): front half over the
-- sinking body, back half (and the pit) under it
for side, l in pairs(SHEETS.lip or {}) do
    add({ type = "sprite", name = "awe-wyrm-lip-" .. side, filename = HG .. "lip-" .. side .. ".png",
        width = l.width, height = l.height, scale = l.scale, shift = l.shift })
end

-- ── plumes: embers, a pulsing glow over the body, its light, heat haze ────
-- One looping animation per mood; the script swaps calm <-> hunt and
-- staggers animation_offset per segment, so the pulse runs down the body.
-- Drawn at the segment's back (target offset 0.9 tiles up).
-- round 7: the mad (hunt) plume pulses faster
local RED = { 1, 0.32, 0.22, 1 }   -- HD round: the hunting plume leans to deep lava red
local RED_PULSE = { 0.55, 0.11, 0.06, 1 }   -- ... and its body-wide pulse is dimmer, so the HD shell still reads
for mood, speed in pairs({ calm = 0.25, hunt = 0.65 }) do
    local function layer(file, w, h, scale, shift, extra)
        local l = { filename = G .. "plume-" .. mood .. "-" .. file .. ".png", width = w, height = h, frame_count = 32,
            line_length = 8, scale = scale, shift = shift }
        for k, v in pairs(extra or {}) do l[k] = v end
        return l
    end
    add({
        type = "animation", name = "awe-wyrm-plume-" .. mood, animation_speed = speed,
        layers = {
            layer("haze", 56, 120, 1, { 0, -1.19 }),
            layer("pulse", 56, 48, 4, { 0, 0.9 }, { blend_mode = "additive", tint = mood == "hunt" and RED_PULSE or nil }),
            layer("light", 56, 48, 4.6, { 0, 0.9 }, { draw_as_light = true, tint = mood == "hunt" and RED or nil }),
            layer("embers", 96, 224, 0.5, { 0, -1.13 }, { blend_mode = "additive", draw_as_glow = true, tint = mood == "hunt" and RED or nil }),
        },
    })
end

-- warning: fissures growing over the warn time, and vanilla's hot crack
-- glow under them
add({
    type = "animation", name = "awe-wyrm-cracks", filename = G .. "cracks.png",
    width = 192, height = 192, frame_count = 16, line_length = 8, scale = 1, animation_speed = 1,
})
add({
    type = "animation", name = "awe-wyrm-fissure",
    filename = "__space-age__/graphics/entity/demolisher/fissure/demolisher-crack-effect.png",
    width = 926, height = 718, frame_count = 15, line_length = 4, scale = 0.22, draw_as_glow = true, animation_speed = 0.5,
})
add({
    type = "sprite", name = "awe-wyrm-bloom", filename = G .. "bloom.png", width = 128, height = 96, scale = 0.5,
    blend_mode = "additive", draw_as_glow = true,
})

-- magma drips: hot glow that fades first, then the cooled crust
add({
    type = "trivial-smoke", name = "awe-wyrm-drip",
    animation = { filename = G .. "drip.png", width = 64, height = 48, frame_count = 1, scale = 0.5 },
    glow_animation = { filename = G .. "drip-glow.png", width = 64, height = 48, frame_count = 1, scale = 0.5,
        blend_mode = "additive", draw_as_glow = true },
    duration = 600, fade_in_duration = 4, fade_away_duration = 240, glow_fade_away_duration = 420,
    spread_duration = 0, start_scale = 1, end_scale = 1, affected_by_wind = false, cyclic = true,
    movement_slow_down_factor = 0, render_layer = "decals",
})

-- ── explosions (all damage lives here) ─────────────────────────────────────
local empty = { filename = "__core__/graphics/empty.png", size = 1, frame_count = 1 }
local function particles(name, n, speed, height)
    if not data.raw["optimized-particle"] or not data.raw["optimized-particle"][name] then return nil end
    return {
        type = "create-particle", particle_name = name, repeat_count = n, offset_deviation = { { -0.8, -0.8 }, { 0.8, 0.8 } },
        initial_height = height or 0.3, initial_vertical_speed = 0.06, initial_vertical_speed_deviation = 0.05,
        speed_from_center = speed or 0.05, speed_from_center_deviation = 0.04,
    }
end
local function smoke(name, n)
    if not data.raw["trivial-smoke"][name] then return nil end
    return { type = "create-trivial-smoke", smoke_name = name, repeat_count = n, offset_deviation = { { -0.6, -0.6 }, { 0.6, 0.6 } },
        speed_from_center = 0.02, speed_from_center_deviation = 0.02, initial_height = 0.4 }
end
local function effects(list)
    local out = {}
    for _, e in pairs(list) do if e then out[#out + 1] = e end end
    return out
end
local function area_damage(radius, amount)
    return {
        type = "area", radius = radius, force = "enemy",
        action_delivery = { type = "instant", target_effects = { { type = "damage", damage = { amount = amount, type = "awe-wildlife" } } } },
    }
end
local function vanilla_anims(name)
    local e = data.raw.explosion[name]
    return e and table.deepcopy(e.animations) or empty
end

-- Bites are zero-length projectiles: a projectile carries the enemy force
-- (an explosion has none), so its area trigger with force = "enemy" hits
-- the players' forces only, never neutral rocks.
local function strike(name, radius, amount, fx)
    add({
        type = "projectile", name = name, flags = { "not-on-map" }, hidden = true, acceleration = 0,
        action = {
            type = "direct",
            action_delivery = { type = "instant", target_effects = effects({
                fx and { type = "create-explosion", entity_name = fx } or nil,
                { type = "nested-result", action = area_damage(radius, amount) },
            }) },
        },
    })
end
-- the head's bite: a snap of grit and sparks with the attack voice
add({
    type = "explosion", name = "awe-wyrm-bite-fx", flags = { "not-on-map" }, hidden = true,
    icon = "__base__/graphics/icons/explosion.png",
    animations = vanilla_anims("explosion-hit"), scale = 1.4,
    sound = FS.wyrm.attack_mad,   -- it only bites while hunting
    created_effect = {
        type = "direct",
        action_delivery = { type = "instant", target_effects = effects({
            particles("vulcanus-stone-particle-small", 6, 0.06),
        }) },
    },
})
strike("awe-wyrm-bite", 1.9, 150, "awe-wyrm-bite-fx")
-- the body's crush: silent area damage under a segment
strike("awe-wyrm-crush", 1.45, 80, nil)
-- breaking the surface: rock spray and dust
local function surface_break(name, big)
    add({
        type = "explosion", name = name, flags = { "not-on-map" }, hidden = true,
        icon = "__base__/graphics/icons/explosion.png", animations = empty,
        sound = big and {
            variations = {
                { filename = "__space-age__/sound/explosions/demolisher-explosion-1.ogg", volume = 0.6 },
                { filename = "__space-age__/sound/explosions/demolisher-explosion-2.ogg", volume = 0.6 },
            }, aggregation = { max_count = 2, remove = true },
        } or nil,
        created_effect = {
            type = "direct",
            action_delivery = { type = "instant", target_effects = effects({
                particles("vulcanus-stone-particle-medium", big and 10 or 4, 0.07, 0.4),
                particles("vulcanus-stone-particle-small", big and 12 or 5, 0.09, 0.4),
                smoke(big and "demolisher-mining-smoke-big" or "demolisher-mining-smoke-small-top", big and 3 or 1),
            }) },
        },
    })
end
surface_break("awe-wyrm-emerge", true)
surface_break("awe-wyrm-emerge-small", false)
-- the moment it breaks out: vanilla's magma eruption
add({
    type = "explosion", name = "awe-wyrm-erupt", flags = { "not-on-map" }, hidden = true,
    icon = "__base__/graphics/icons/explosion.png",
    animations = vanilla_anims("small-demolisher-fissure-explosion"), height = 0.5,
    light = { intensity = 1, size = 18, color = { r = 1, g = 0.45, b = 0.1 } },
    created_effect = {
        type = "direct",
        action_delivery = { type = "instant", target_effects = effects({
            particles("vulcanus-stone-particle-big", 4, 0.08, 0.5),
            smoke("magma-eruption-dark-smoke", 4),
        }) },
    },
})
-- death, per segment: an eruption, shell debris, dying smoke
add({
    type = "explosion", name = "awe-wyrm-burst", flags = { "not-on-map" }, hidden = true,
    icon = "__base__/graphics/icons/explosion.png",
    animations = vanilla_anims("small-demolisher-fissure-explosion"), height = 0.8, scale = 1.2,
    light = { intensity = 1, size = 14, color = { r = 1, g = 0.6, b = 0.25 } },
    sound = {
        variations = {
            { filename = "__space-age__/sound/explosions/demolisher-explosion-1.ogg", volume = 0.7 },
            { filename = "__space-age__/sound/explosions/demolisher-explosion-2.ogg", volume = 0.7 },
        }, aggregation = { max_count = 3, remove = true },
    },
    created_effect = {
        type = "direct",
        action_delivery = { type = "instant", target_effects = effects({
            particles("demolisher-shell-particle-big", 5, 0.08, 0.8),
            particles("demolisher-shell-particle-small", 10, 0.1, 0.8),
            particles("vulcanus-stone-particle-medium", 8, 0.08, 0.6),
            smoke("demolisher-dying-smoke", 2),
        }) },
    },
})

-- ── hitbox ─────────────────────────────────────────────────────────────────
local hit_effects = require("__base__.prototypes.entity.hit-effects")
-- One shared health pool: the script polls the hitboxes every few ticks
-- (no damage event handler), subtracts what they lost from the pool and
-- shows the pool on the head's hitbox.
add({
    type = "simple-entity-with-force",
    name = "awe-wyrm-hitbox",
    icon = "__space-age__/graphics/icons/medium-demolisher.png",
    flags = { "placeable-off-grid", "not-on-map", "not-blueprintable", "not-deconstructable", "not-repairable",
        "not-flammable", "no-copy-paste", "not-upgradable", "not-in-kill-statistics" },
    hidden = true,
    max_health = 100000,
    is_military_target = true,
    collision_box = { { -1.1, -1.1 }, { 1.1, 1.1 } },
    collision_mask = { layers = {} },
    selection_box = { { -1.2, -1.2 }, { 1.2, 1.2 } },
    selection_priority = 60,
    damaged_trigger_effect = hit_effects.rock(),
    resistances = {
        { type = "physical", decrease = 2, percent = 25 },
        { type = "impact", percent = 60 },
        { type = "fire", percent = 100 },
        { type = "explosion", decrease = 5, percent = 20 },
        { type = "laser", percent = 20 },
        { type = "electric", percent = 10 },
        { type = "acid", percent = 50 },
        { type = "poison", percent = 100 },
        { type = "awe-wildlife", percent = 100 },
    },
    picture = { filename = "__core__/graphics/empty.png", size = 1 },
    render_layer = "object",
})

-- ── sounds (the creature's voice comes from fauna_sounds.lua) ─────────────
local S = "__space-age__/sound/enemies/demolisher/"
local function sound(name, def)
    def.type = "sound"; def.name = name; def.category = def.category or "enemy"
    add(def)
end
sound("awe-wyrm-rumble", { filename = S .. "demolisher-tail-rumble.ogg", volume = 1.0, audible_distance_modifier = 2.0 })
sound("awe-wyrm-move", { variations = { { filename = S .. "demolisher-moves.ogg", volume = 0.7 },
    { filename = S .. "demolisher-head-moves.ogg", volume = 0.7 } }, audible_distance_modifier = 1.5 })

data:extend(protos)
