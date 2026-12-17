-- the Bloat Fly, Gleba's flyer (FAUNA.md "Roles").
-- A mire blowfly gorged on spores: smoky veined wings, armoured plum plates
-- over a swollen abdomen that glows acid yellow-green. It is a unit that flies
-- (empty collision mask, drawn on the air layer about 2 tiles above its
-- shadow), so walls, rock and pillars don't stop it; turrets shoot it like
-- any unit. Two prototypes share the sheets: "-calm" (just dropped from the
-- ceiling: slow, dim, buzzing) and the hunter (fast, bright, spitting acid
-- globs). The script (scripts/creatures/gleba_fly.lua) swaps one for the other.
-- All its damage is awe-wildlife: walls, gates and supports take none.
-- Sheets: dev/blender/gleba/bloatfly.py and build.py.
if not mods["space-age"] then return end

local S = require("prototypes.gleba_sprites")
-- HD sheets (dev/blender/hd/bloatfly, HD-SPEC): colour 128 px/tile, glow and
-- shadow 64 px/tile, a calm and a mad glow sheet; used whenever present
local hd_ok, HD = pcall(require, "prototypes.hd.bloatfly")
if not hd_ok then HD = nil end
if not S.fly_fly and not HD then return end
local FS = require("prototypes.sounds")
local FP = require("prototypes.footsteps")   -- walking_sound + run-frame positions
local util = require("util")
local smoke_animations = require("__base__.prototypes.entity.smoke-animations")

local G = "__alien-wildlife-enemies__/graphics/gleba/"
local ICON = HD and "__alien-wildlife-enemies__/graphics/hd/bloatfly/icon.png" or G .. "bloatfly/icon.png"
local ACID = { 0.78, 1.0, 0.23 }
local protos = {}
local function add(p) protos[#protos + 1] = p end
local function premul(c, a) return { c[1] * a, c[2] * a, c[3] * a, a } end

local function sheet(m, extra)
    local t = { width = m.width, height = m.height, line_length = m.line_length, direction_count = m.direction_count,
        shift = m.shift, scale = m.scale, surface = "gleba", usage = "enemy" }
    if m.frame_count and m.frame_count > 1 then t.frame_count = m.frame_count end
    if #m.filenames > 1 then
        t.filenames = {}
        for i, f in pairs(m.filenames) do t.filenames[i] = G .. "bloatfly/" .. f end
        t.lines_per_file = m.lines_per_file
    else
        t.filename = G .. "bloatfly/" .. m.filenames[1]
    end
    for k, v in pairs(extra or {}) do t[k] = v end
    return t
end

local function hd_sheet(m, extra)
    local t = { width = m.width, height = m.height, line_length = m.line_length, direction_count = m.direction_count,
        shift = m.shift, scale = m.scale, surface = "gleba", usage = "enemy" }
    if m.frame_count and m.frame_count > 1 then t.frame_count = m.frame_count end
    if #m.filenames > 1 then
        t.filenames = m.filenames
        t.lines_per_file = m.lines_per_file
    else
        t.filename = m.filenames[1]
    end
    for k, v in pairs(extra or {}) do t[k] = v end
    return t
end

-- calm picks the calm glow sheet (dimmer, deeper green); the HD glow sheets
-- carry their own colour, so they are drawn untinted
local function anim(key, speed, glow_tint, calm)
    local H = HD and HD[key]
    if H then
        local layers = { hd_sheet(H.color, { animation_speed = speed }) }
        local g = (calm and H.glowcalm) or H.glow
        if g then
            layers[#layers + 1] = hd_sheet(g, { animation_speed = speed, draw_as_glow = true, blend_mode = "additive" })
        end
        if H.shadow then
            layers[#layers + 1] = hd_sheet(H.shadow, { animation_speed = speed, draw_as_shadow = true })
        end
        return { layers = layers }
    end
    local layers = { sheet(S["fly_" .. key], { animation_speed = speed }) }
    if S["fly_" .. key .. "_glow"] then
        layers[#layers + 1] = sheet(S["fly_" .. key .. "_glow"], { animation_speed = speed, draw_as_glow = true, blend_mode = "additive", tint = glow_tint })
    end
    if S["fly_" .. key .. "_shadow"] then
        layers[#layers + 1] = sheet(S["fly_" .. key .. "_shadow"], { animation_speed = speed, draw_as_shadow = true })
    end
    return { layers = layers }
end

local function sv(def, n)
    local d = table.deepcopy(def)
    d.aggregation = { max_count = n or 2, remove = true, count_already_playing = true }
    return d
end

local function tint_all(t, color, seen)
    seen = seen or {}
    if type(t) ~= "table" or seen[t] then return end
    seen[t] = true
    if t.filename or t.filenames or t.stripes then t.tint = color end
    for _, v in pairs(t) do tint_all(v, color, seen) end
end

-- ── effects ────────────────────────────────────────────────────────────────
local glow = smoke_animations.trivial_smoke_animation({ animation_speed = 0.4, scale = 0.35, tint = premul(ACID, 0.6) })
tint_all(glow, premul(ACID, 0.6))
add({
    type = "trivial-smoke", name = "awe-gleba-spore-acid",
    animation = smoke_animations.trivial_smoke_animation({ animation_speed = 0.4, scale = 0.35, tint = premul(ACID, 0.5) }),
    glow_animation = glow, glow_fade_away_duration = 60,
    duration = 100, fade_in_duration = 6, fade_away_duration = 60, start_scale = 0.3, end_scale = 0.9,
    affected_by_wind = false, cyclic = true, movement_slow_down_factor = 0.97, render_layer = "smoke", show_when_smoke_off = true,
})
add({
    type = "trivial-smoke", name = "awe-gleba-ring-acid",
    animation = { filename = G .. "fx/ring.png", size = 256, frame_count = 1, scale = 0.5, blend_mode = "additive", draw_as_glow = true },
    color = premul(ACID, 0.85), start_scale = 0.1, end_scale = 0.6, duration = 22, fade_in_duration = 2, fade_away_duration = 16,
    affected_by_wind = false, cyclic = true, render_layer = "lower-object-above-shadow", show_when_smoke_off = true,
})

local function particles(name, n, speed, vz, height)
    if not data.raw["optimized-particle"][name] then return nil end
    return {
        type = "create-particle", particle_name = name, repeat_count = n, repeat_count_deviation = math.floor(n / 3),
        initial_height = height or 0.1, initial_height_deviation = 0.2, speed_from_center = speed, speed_from_center_deviation = speed * 0.6,
        initial_vertical_speed = vz, initial_vertical_speed_deviation = math.abs(vz) * 0.5,
        offset_deviation = { { -0.5, -0.5 }, { 0.5, 0.5 } }, frame_speed = 1, frame_speed_deviation = 0.3,
    }
end
local function smoke(name, n, height, dev, from_center)
    return { type = "create-trivial-smoke", smoke_name = name, repeat_count = n, initial_height = height or 0,
        offset_deviation = dev or { { -0.4, -0.4 }, { 0.4, 0.4 } }, speed_from_center = from_center or 0.01,
        speed_from_center_deviation = 0.01, starting_frame_deviation = 10 }
end
local function list(...)
    local out = {}
    for _, v in pairs({ ... }) do if v then out[#out + 1] = v end end
    return out
end
local function explosion(name, effects, light, sound)
    add({
        type = "explosion", name = name, hidden = true, flags = { "not-on-map" }, animations = util.empty_sprite(),
        light = light, sound = sound, light_intensity_factor_initial = 1, light_intensity_factor_final = 0,
        light_size_factor_initial = 0.6, light_size_factor_final = 1.2,
        created_effect = { type = "direct", action_delivery = { type = "instant", target_effects = effects } },
    })
end
local mud = data.raw["optimized-particle"]["awe-gleba-mud-particle"] and "awe-gleba-mud-particle" or "big-rock-stone-particle-small"
local goo = data.raw["optimized-particle"]["gleba-blood-particle"] and "gleba-blood-particle" or nil

-- out of the ceiling dark: grit rains down, spores bloom where it hangs
explosion("awe-gleba-bloatfly-drop", list(
    particles("big-rock-stone-particle-small", 10, 0.01, -0.08, 4.5),
    particles(mud, 6, 0.01, -0.06, 4.0),
    smoke("awe-gleba-spore-acid", 4, 1.8, { { -0.6, -0.6 }, { 0.6, 0.6 } }, 0.015)
), { intensity = 0.5, size = 5, color = { 0.7, 1, 0.3 } })
-- back up into the dark
explosion("awe-gleba-bloatfly-rise", list(
    smoke("awe-gleba-spore-acid", 5, 2.2, { { -0.5, -0.5 }, { 0.5, 0.5 } }, 0.02),
    particles("big-rock-stone-particle-small", 4, 0.01, -0.05, 4.5)
))
-- the spit lands: an acid splash with a flash, and a bubbling puddle that
-- fades over a few seconds (a decal-layer smoke: no entity, no damage)
add({
    type = "trivial-smoke", name = "awe-gleba-acid-puddle",
    animation = { filename = "__base__/graphics/entity/acid-splash/acid-splash-1.png", line_length = 8, width = 210, height = 224,
        frame_count = 26, animation_speed = 0.35, shift = util.by_pixel(-6, -4), scale = 0.42, tint = premul(ACID, 0.85),
        draw_as_glow = true },
    duration = 300, fade_in_duration = 4, fade_away_duration = 180, start_scale = 1, end_scale = 1,
    affected_by_wind = false, cyclic = false, render_layer = "lower-object", show_when_smoke_off = true,
})
explosion("awe-gleba-bloatfly-splash", list(
    smoke("awe-gleba-ring-acid", 1, 0, { { 0, 0 }, { 0, 0 } }),
    smoke("awe-gleba-acid-puddle", 1, 0, { { -0.15, -0.15 }, { 0.15, 0.15 } }),
    smoke("awe-gleba-spore-acid", 4, 0.3, { { -0.4, -0.4 }, { 0.4, 0.4 } }, 0.02),
    goo and particles(goo, 16, 0.06, 0.07, 0.3) or nil
), { intensity = 0.9, size = 6, color = { 0.7, 1, 0.3 } })
-- the spit leaves the fly: an acid-green burst at its mouth, drawn up there
add({
    type = "explosion", name = "awe-gleba-bloatfly-muzzle", hidden = true, flags = { "not-on-map" }, height = HD and 2.1 or 1.9,
    animations = { { filename = G .. "fx/pulse.png", size = 128, frame_count = 8, line_length = 8, animation_speed = 0.8,
        scale = 0.32, tint = premul(ACID, 0.9), blend_mode = "additive", draw_as_glow = true } },
    light = { intensity = 0.8, size = 4, color = { 0.7, 1, 0.3 } },
    light_intensity_factor_initial = 1, light_intensity_factor_final = 0, light_size_factor_initial = 0.6, light_size_factor_final = 1.2,
    created_effect = { type = "direct", action_delivery = { type = "instant", target_effects = list(
        smoke("awe-gleba-spore-acid", 3, 1.9, { { -0.2, -0.2 }, { 0.2, 0.2 } }, 0.03),
        goo and particles(goo, 5, 0.03, 0.02, 1.9) or nil
    ) } },
})
-- death: the abdomen bursts
explosion("awe-gleba-bloatfly-pop", list(
    smoke("awe-gleba-spore-acid", 8, 1.8, { { -0.5, -0.5 }, { 0.5, 0.5 } }, 0.03),
    smoke("awe-gleba-ring-acid", 1, 0, { { 0, 0 }, { 0, 0 } }),
    goo and particles(goo, 18, 0.06, 0.02, 2.0) or nil
), { intensity = 0.9, size = 7, color = { 0.7, 1, 0.3 } })

-- the spit: an arcing acid stream (vanilla's spitter stream, re-tinted acid
-- yellow-green, thicker, trailing spores); it hurts only the player's side,
-- awe-wildlife damage only (walls and supports resist it), never neutral
-- entities (no special_neutral_target_damage: rock and trees are safe)
local src = data.raw["stream"]["acid-stream-spitter-big"] or data.raw["stream"]["acid-stream-spitter-medium"] or data.raw["stream"]["acid-stream-spitter-small"]
local stream = table.deepcopy(src)
stream.name = "awe-gleba-bloatfly-stream"
stream.special_neutral_target_damage = nil
stream.action = nil
local burn = src.initial_action and src.initial_action[1] and src.initial_action[1].action_delivery
    and src.initial_action[1].action_delivery.target_effects and src.initial_action[1].action_delivery.target_effects[1]
stream.initial_action = {
    { type = "direct", action_delivery = { type = "instant", target_effects = list(
        burn and burn.type == "play-sound" and burn or nil,
        { type = "create-entity", entity_name = "awe-gleba-bloatfly-splash" }
    ) } },
    { type = "area", radius = 1.6, force = "enemy", ignore_collision_condition = true, action_delivery = { type = "instant",
        target_effects = { { type = "damage", damage = { amount = 64, type = "awe-wildlife" } } } } },
}
for _, key in pairs({ "particle", "spine_animation" }) do
    local a = stream[key]
    if a then
        a.tint = ACID
        a.scale = (a.scale or 0.5) * 1.35
        a.draw_as_glow = true
    end
end
if stream.shadow then stream.shadow.scale = (stream.shadow.scale or 0.5) * 1.35 end
stream.particle_horizontal_speed = 0.22             -- slower than a spitter's: the arc is easy to follow
stream.particle_vertical_acceleration = (stream.particle_vertical_acceleration or 0.0045) * 0.55
stream.smoke_sources = { { name = "awe-gleba-spore-acid", frequency = 0.35, deviation = { 0.15, 0.15 }, starting_frame_deviation = 5 } }
stream.stream_light = { intensity = 0.45, size = 3, color = { 0.7, 1, 0.3 } }
stream.ground_light = { intensity = 0.2, size = 2, color = { 0.7, 1, 0.3 } }
add(stream)

-- where the stream leaves the fly: its mouth, about 1.9 tiles up, a little
-- ahead of the body in the direction it faces
local function mouths()
    local out = {}
    for k = 0, 15 do
        local a = k / 16 * 2 * math.pi
        out[#out + 1] = { k / 16, HD and { math.sin(a) * 0.95, -2.08 - math.cos(a) * 0.67 } or { math.sin(a) * 0.45, -1.9 - math.cos(a) * 0.3 } }
    end
    return out
end

-- ── the fly ────────────────────────────────────────────────────────────────
add({
    type = "corpse", name = "awe-gleba-bloatfly-corpse", icon = ICON, icon_size = 64, hidden = true,
    flags = { "placeable-neutral", "placeable-off-grid", "not-on-map" },
    selection_box = { { -0.6, -0.6 }, { 0.6, 0.6 } }, selectable_in_game = false,
    time_before_removed = 60 * 30, subgroup = "corpses", order = "c[corpse]-d[awe-bloatfly]",
    final_render_layer = "lower-object-above-shadow",
    animation = anim("corpse", 1, premul(ACID, 0.3)),
})

local function fly(name, calm)
    return {
        type = "unit",
        name = name,
        icon = ICON, icon_size = 64,
        subgroup = "enemies", order = calm and "gleba-z-awe-bloatfly-calm" or "gleba-z-awe-bloatfly",
        hidden_in_factoriopedia = calm or nil,
        flags = { "placeable-player", "placeable-enemy", "placeable-off-grid", "not-repairable", "breaths-air", "get-by-unit-number" },
        max_health = 220,
        healing_per_tick = 0.02,
        resistances = { { type = "poison", percent = 70 }, { type = "acid", percent = 50 }, { type = "awe-wildlife", percent = 100 } },
        collision_box = { { -0.3, -0.3 }, { 0.3, 0.3 } },
        collision_mask = { layers = {} },               -- flies over walls, rock and pillars
        selection_box = HD and { { -1.2, -3.3 }, { 1.2, -1.3 } } or { { -0.9, -3.0 }, { 0.9, -1.3 } },   -- HD fly is 1.5x
        hit_visualization_box = HD and { { -0.7, -2.8 }, { 0.7, -1.8 } } or { { -0.5, -2.6 }, { 0.5, -1.7 } },
        sticker_box = HD and { { -0.7, -2.8 }, { 0.7, -1.8 } } or { { -0.5, -2.6 }, { 0.5, -1.7 } },
        render_layer = "air-object",
        impact_category = "organic",
        radar_range = 0,
        vision_distance = 20,
        movement_speed = calm and 0.045 or 0.11,
        distance_per_frame = 0.035,
        rotation_speed = 0.06,
        distraction_cooldown = 120,
        min_pursue_time = 300,
        max_pursue_distance = 24,
        absorptions_to_join_attack = {},
        ai_settings = { allow_try_return_to_spawner = false, destroy_when_commands_fail = false, join_attacks = false, do_separation = true },
        light = { intensity = calm and 0.3 or 0.8, size = calm and 4.5 or 7.5, color = { 0.7, 1, 0.3 }, minimum_darkness = 0.15 },
        damaged_trigger_effect = { type = "create-entity", entity_name = "gleba-enemy-damaged-explosion",
            offsets = { { 0, HD and -2.3 or -2.1 } }, offset_deviation = { { -0.4, -0.4 }, { 0.4, 0.4 } } },
        dying_explosion = "awe-gleba-bloatfly-pop",
        corpse = "awe-gleba-bloatfly-corpse",
        dying_sound = sv(FS.bloatfly.death, 2),
        warcry = sv(FS.bloatfly.aggro, 2),
        working_sound = FS.voice("bloatfly", not calm, 2),
        walking_sound = FP.bloatfly.walking_sound, running_sound_animation_positions = FP.bloatfly.positions,
        run_animation = anim("fly", 1, calm and premul(ACID, 0.45) or ACID, calm),
        -- engine-drawn life that runs even while it hangs still: a breathing
        -- glow round the abdomen, and spores drifting off it
        stateless_visualisation = {
            { count = 1, render_layer = "air-object",
              animation = { filename = G .. "fx/pulse.png", size = 128, frame_count = 8, line_length = 8,
                  animation_speed = calm and 0.1 or 0.6, scale = calm and 0.5 or 0.8, shift = { 0, HD and -2.25 or -1.95 },
                  frame_sequence = (not calm) and { 1, 4, 2, 6, 3, 8, 5, 7 } or nil,
                  tint = premul(ACID, calm and 0.1 or 0.4), blend_mode = "additive", draw_as_glow = true } },
            { period = calm and 26 or 5, probability = 0.9, count = calm and 1 or 2, render_layer = "air-object",
              animation = { filename = G .. "fx/glob.png", size = 48, frame_count = 4, line_length = 4, animation_speed = 0.25,
                  scale = 0.22, shift = { 0, HD and -2.2 or -1.9 }, tint = premul(ACID, 0.8), blend_mode = "additive", draw_as_glow = true },
              offset_x = { -0.45, 0.45 }, offset_y = { -0.15, 0.7 },
              speed_x = { -0.004, 0.004 }, speed_y = { -0.012, -0.004 },
              begin_scale = 1, end_scale = 0.15, fade_in_progress_duration = 0.1, fade_out_progress_duration = 0.6 },
        },
        attack_parameters = {
            type = "stream",
            ammo_category = "biological",
            range = 9,
            min_attack_distance = 4,
            cooldown = calm and 120 or 106,             -- hunter (round 7): x 0.88; the warmup keeps the spit on the wind-up
            cooldown_deviation = 0.2,
            warmup = 16,                                -- the wind-up in the attack frames
            projectile_creation_parameters = mouths(),
            use_shooter_direction = true,
            lead_target_for_projectile_speed = 0.22,
            sound = sv(calm and FS.bloatfly.attack or FS.bloatfly.attack_mad, 3),
            ammo_type = {
                action = { type = "direct", action_delivery = { type = "stream", stream = "awe-gleba-bloatfly-stream",
                    source_effects = { { type = "create-explosion", entity_name = "awe-gleba-bloatfly-muzzle" } } } },
            },
            animation = anim("attack", 0.22, ACID, calm),
        },
    }
end
add(fly("awe-gleba-bloatfly", false))
add(fly("awe-gleba-bloatfly-calm", true))

data:extend(protos)
