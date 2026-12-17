-- Gleba's wildlife.
--
--   * Mire Stalker: a spider-unit like the vanilla pentapods. Torso: one
--     64-direction sprite (colour, a teal glow layer drawn as glow, a soft
--     light layer, a shadow); legs: segment sprites the engine stretches
--     between hip, knee and foot (32 directions each). The engine walks it,
--     plants its feet (each footfall fires a mud splash and a teal ripple;
--     while it attacks, a magenta shockwave that hurts what stands there),
--     attacks, plays its voices and dies; the script only brings it out of
--     the rock and sends it back in (scripts/creatures/gleba_walker.lua).
--   * Mire Skitterer: a small unit with a glowing lantern bladder (glow
--     layer, its own light), 16-direction run and attack animations.
--
-- All their damage is "awe-wildlife" (prototypes/damage.lua);
-- a host may make its walls immune. Voices: prototypes/sounds.lua.
-- Sheets come from dev/blender/gleba/ (build.py writes
-- gleba_sprites.lua). Design sheet: the media folder's gleba/v3/design.md.
if not mods["space-age"] then return end

local S = require("prototypes.gleba_sprites")
local FX = require("prototypes.gleba_fx")
local FS = require("prototypes.sounds")
local G = "__alien-wildlife-enemies__/graphics/gleba/"

local protos = {}
local function add(p) protos[#protos + 1] = p end

local function sheet(m, sub, extra)
    local t = { width = m.width, height = m.height, line_length = m.line_length, direction_count = m.direction_count,
        shift = m.shift, scale = m.scale, surface = "gleba", usage = "enemy" }
    if m.frame_count and m.frame_count > 1 then t.frame_count = m.frame_count end
    if #m.filenames > 1 then
        t.filenames = {}
        for i, f in pairs(m.filenames) do t.filenames[i] = G .. sub .. "/" .. f end
        t.lines_per_file = m.lines_per_file
    else
        t.filename = G .. sub .. "/" .. m.filenames[1]
    end
    for k, v in pairs(extra or {}) do t[k] = v end
    return t
end

local function with_aggregation(def, n)
    local d = table.deepcopy(def)
    d.aggregation = { max_count = n or 2, remove = true, count_already_playing = true }
    return d
end

-- ── Mire Stalker ───────────────────────────────────────────────────────────
local STALKER = {
    height = 2.0,             -- torso drawn this high over its centre
    hip = 1.6,                -- hip mount radius (projected)
    foot = 5.4,               -- foot rest radius
    legs = { 0.1, 0.3, 0.5, 0.7, 0.9 },
    groups = { 1, 3, 5, 2, 4 },
    speed = 0.25,
}

local function trample(amount, radius)
    return {
        type = "nested-result",
        action = { type = "area", radius = radius, force = "enemy", action_delivery = { type = "instant",
            target_effects = { { type = "damage", damage = { amount = amount, type = "awe-wildlife" } } } } },
    }
end

local leg_part = function(m, shadow)
    return { middle = sheet(m, "stalker", shadow and { draw_as_shadow = true } or nil), middle_offset_from_top = 0.05, middle_offset_from_bottom = 0.05 }
end

local function stalker_leg(name, speed)
  return {
    type = "spider-leg",
    name = name,
    hidden = true,
    icon = "__space-age__/graphics/icons/big-stomper.png",
    collision_box = { { -0.05, -0.05 }, { 0.05, 0.05 } },
    selection_box = { { -0.5, -0.5 }, { 0.5, 0.5 } },
    collision_mask = { layers = { player = true, train = true, is_object = true } },
    flags = { "not-repairable" },
    selectable_in_game = false,
    max_health = 100,
    target_position_randomisation_distance = 0.3,
    minimal_step_size = 1.4,
    stretch_force_scalar = 1.5,
    initial_movement_speed = 0.06 * speed,
    movement_acceleration = 0.03 * speed,
    base_position_selection_distance = 5.5,
    movement_based_position_selection_distance = 4,
    knee_height = 2.4,
    knee_distance_factor = 0.42,
    ankle_height = 0.25,
    hip_flexibility = 0.7,
    walking_sound_volume_modifier = 0.6,
    upper_leg_dying_trigger_effects = { { position = 0.5, effect = { { type = "create-entity", entity_name = "awe-gleba-leg-die" } } } },
    lower_leg_dying_trigger_effects = { { position = 0.6, effect = { { type = "create-entity", entity_name = "awe-gleba-leg-die" } } } },
    graphics_set = {
        upper_part = leg_part(S.leg_thigh),
        lower_part = leg_part(S.leg_shin),
        upper_part_shadow = leg_part(S.leg_thigh, true),
        lower_part_shadow = leg_part(S.leg_shin, true),
        joint = sheet(S.leg_knee, "stalker"),
        joint_shadow = sheet(S.leg_knee, "stalker", { draw_as_shadow = true }),
        joint_render_layer = "under-elevated",
        foot = sheet(S.leg_foot, "stalker"),
        foot_shadow = sheet(S.leg_foot, "stalker", { draw_as_shadow = true }),
    },
}
end
add(stalker_leg("awe-gleba-stalker-leg", STALKER.speed))
-- mad (round 7): legs 8% quicker, so it moves about 8% faster
add(stalker_leg("awe-gleba-stalker-leg-mad", STALKER.speed * 1.08))

local function legs_spec(leg)
    local out = {}
    for i, o in pairs(STALKER.legs) do
        local a = 2 * math.pi * o
        out[i] = {
            leg = leg,
            mount_position = { math.sin(a) * STALKER.hip, -math.cos(a) * STALKER.hip * 0.8 + 0.25 },
            ground_position = { math.sin(a) * STALKER.foot, -math.cos(a) * STALKER.foot },
            walking_group = STALKER.groups[i],
            leg_hit_the_ground_trigger = {
                { type = "create-entity", entity_name = "awe-gleba-footfall" },
                trample(25, 0.9),
            },
            leg_hit_the_ground_when_attacking_trigger = {
                { type = "create-entity", entity_name = "awe-gleba-stomp" },
                trample(70, 2.2),
                { type = "play-sound", sound = with_aggregation(FS.stalker.attack, 2) },
            },
        }
    end
    return out
end

local FX = "__alien-wildlife-enemies__/graphics/gleba/fx/"
local function torso(mad)
    local glow = mad and { 0.55, 1.0, 0.95 } or { 0.25, 1.0, 0.85 }     -- mad: a notch hotter
    local light = mad and { 0.35, 1.0, 0.9 } or { 0.2, 0.9, 0.75 }
    return {
        animation = { layers = {
            sheet(S.torso, "stalker"),
            sheet(S.torso_glow, "stalker", { draw_as_glow = true, blend_mode = "additive", tint = glow }),
            sheet(S.torso_light, "stalker", { draw_as_light = true, tint = light }),
        } },
        shadow_animation = sheet(S.torso_shadow, "stalker", { draw_as_shadow = true }),
        render_layer = "under-elevated",
        base_render_layer = "higher-object-above",
    }
end

-- the crown's breathing (calm: slow teal), or when mad a fast flickering
-- pulse with spores puffing off the chimneys (round 7, Gleba's anger cue)
local function crown_life(mad)
    local out = {
        { count = 1, render_layer = "air-object",
          animation = { filename = FX .. "pulse.png", size = 128, frame_count = 8, line_length = 8,
              animation_speed = mad and 0.45 or 0.09, scale = mad and 1.0 or 0.85, shift = { 0, -3.0 },
              frame_sequence = mad and { 1, 3, 2, 5, 4, 7, 6, 8, 5, 3 } or nil,
              tint = mad and { 0.35, 0.95, 0.85, 0.5 } or { 0.15, 0.6, 0.5, 0.3 }, blend_mode = "additive", draw_as_glow = true } },
    }
    if mad then
        out[2] = { period = 9, probability = 0.9, count = 1, render_layer = "air-object",
            animation = { filename = FX .. "glob.png", size = 48, frame_count = 4, line_length = 4, animation_speed = 0.25,
                scale = 0.3, shift = { 0, -3.3 }, tint = { 0.5, 1.0, 0.9, 0.8 }, blend_mode = "additive", draw_as_glow = true },
            offset_x = { -0.6, 0.6 }, offset_y = { -0.4, 0.4 }, speed_x = { -0.008, 0.008 }, speed_y = { -0.02, -0.008 },
            begin_scale = 1, end_scale = 0.2, fade_in_progress_duration = 0.1, fade_out_progress_duration = 0.6 }
    end
    return out
end

local TIERS = { { 3500, 1.0 }, { 6500, 1.3 }, { 11000, 1.7 } }
for tier, t in pairs(TIERS) do
  for _, mad in pairs({ false, true }) do
    local hp, dmg = t[1], t[2]
    add({
        type = "spider-unit",
        name = "awe-gleba-stalker-" .. tier .. (mad and "-mad" or ""),
        icon = "__space-age__/graphics/icons/big-stomper.png",
        subgroup = "enemies",
        order = "gleba-z-awe-stalker-" .. tier,
        hidden_in_factoriopedia = true,
        flags = { "placeable-player", "placeable-enemy", "placeable-off-grid", "breaths-air", "not-repairable" },
        collision_box = { { -1.5, -1.5 }, { 1.5, 1.5 } },
        collision_mask = { layers = {} },
        sticker_box = { { -1.5, -1.5 }, { 1.5, 1.5 } },
        selection_box = { { -2.2, -2.2 }, { 2.2, 2.2 } },
        drawing_box_vertical_extension = 3,
        max_health = hp,
        healing_per_tick = hp / 600 / 60,
        resistances = {
            { type = "physical", decrease = 3, percent = 25 },
            { type = "impact", percent = 80 },
            { type = "laser", percent = 30 },
            { type = "acid", percent = 50 },
            { type = "poison", percent = 90 },
            { type = "awe-wildlife", percent = 100 },
        },
        impact_category = "organic",
        torso_bob_speed = 0.15,
        torso_rotation_speed = 0.012,
        height = STALKER.height,
        radar_range = 0,
        vision_distance = 24,
        distraction_cooldown = 240,
        min_pursue_time = 8 * 60,
        max_pursue_distance = 24,
        is_military_target = true,
        ai_settings = { allow_try_return_to_spawner = false, destroy_when_commands_fail = false, join_attacks = false, do_separation = false },
        attack_parameters = {
            type = "projectile",
            ammo_category = "melee",
            range = 5,
            min_attack_distance = 3,
            cooldown = mad and 66 or 75,                 -- mad (round 7): x 0.88
            cooldown_deviation = 0.15,
            range_mode = "bounding-box-to-bounding-box",
            ammo_type = {
                target_type = "position",
                action = { type = "direct", action_delivery = { type = "instant", target_effects = {
                    { type = "create-entity", entity_name = "awe-gleba-spore-blast" },
                    trample(90 * dmg, 2.6),
                } } },
            },
            sound = mad and FS.stalker.attack_mad or FS.stalker.attack,
        },
        working_sound = FS.voice("stalker", mad, 6),   -- round 8: calm idle, or the agitated loop when mad
        warcry = FS.stalker.aggro,
        dying_sound = FS.stalker.death,
        damaged_trigger_effect = gleba_hit_effects and gleba_hit_effects() or nil,
        dying_explosion = "awe-gleba-stalker-death",
        corpse = S.corpse and "awe-gleba-stalker-corpse" or nil,
        loot = {
            { type = "item", name = "bioflux", amount_min = 2 * tier, amount_max = 4 * tier },
            { type = "item", name = "spoilage", amount_min = 4, amount_max = 8 },
        },
        graphics_set = torso(mad),
        stateless_visualisation = crown_life(mad),
        spider_engine = { walking_group_overlap = 0.5, legs = legs_spec(mad and "awe-gleba-stalker-leg-mad" or "awe-gleba-stalker-leg") },
    })
  end
end

if S.corpse then
    add({
        type = "corpse",
        name = "awe-gleba-stalker-corpse",
        icon = "__space-age__/graphics/icons/big-stomper.png",
        hidden = true,
        flags = { "placeable-neutral", "placeable-off-grid", "not-on-map" },
        selection_box = { { -2, -2 }, { 2, 2 } },
        selectable_in_game = false,
        time_before_removed = 60 * 45,
        subgroup = "corpses",
        order = "c[corpse]-d[awe-stalker]",
        final_render_layer = "corpse",
        animation = { layers = {
            sheet(S.corpse, "stalker"),
            S.corpse_shadow and sheet(S.corpse_shadow, "stalker", { draw_as_shadow = true }) or nil,
        } },
    })
end

-- ── Mire Skitterer ─────────────────────────────────────────────────────────
local function anim(key, speed, mad)
    local layers = { sheet(S["skitter_" .. key], "skitter", { animation_speed = speed }) }
    if S["skitter_" .. key .. "_glow"] then
        layers[#layers + 1] = sheet(S["skitter_" .. key .. "_glow"], "skitter",
            { animation_speed = speed, draw_as_glow = true, blend_mode = "additive", tint = mad and { 1.0, 0.55, 0.85 } or { 1.0, 0.35, 0.72 } })
    end
    if S["skitter_" .. key .. "_shadow"] then
        layers[#layers + 1] = sheet(S["skitter_" .. key .. "_shadow"], "skitter", { animation_speed = speed, draw_as_shadow = true })
    end
    return { layers = layers }
end

if S.skitter_run then
    add({
        type = "corpse",
        name = "awe-gleba-skitterer-corpse",
        icon = "__space-age__/graphics/icons/small-wriggler.png",
        hidden = true,
        flags = { "placeable-neutral", "placeable-off-grid", "not-on-map" },
        selection_box = { { -0.5, -0.5 }, { 0.5, 0.5 } },
        selectable_in_game = false,
        time_before_removed = 60 * 30,
        subgroup = "corpses",
        order = "c[corpse]-d[awe-skitterer]",
        final_render_layer = "lower-object-above-shadow",
        animation = anim("corpse", 1),
    })

    local function skitterer(mad)
      return {
        type = "unit",
        name = "awe-gleba-skitterer" .. (mad and "-mad" or ""),
        icon = "__space-age__/graphics/icons/small-wriggler.png",
        subgroup = "enemies",
        order = "gleba-z-awe-skitterer",
        hidden_in_factoriopedia = true,
        flags = { "placeable-player", "placeable-enemy", "placeable-off-grid", "not-repairable", "breaths-air" },
        max_health = 70,
        healing_per_tick = 0.01,
        resistances = { { type = "poison", percent = 60 }, { type = "acid", percent = 30 }, { type = "awe-wildlife", percent = 100 } },
        collision_box = { { -0.25, -0.25 }, { 0.25, 0.25 } },
        selection_box = { { -0.6, -0.8 }, { 0.6, 0.4 } },
        sticker_box = { { -0.4, -0.4 }, { 0.4, 0.4 } },
        collision_mask = { layers = { player = true, train = true, is_object = true }, not_colliding_with_itself = true },
        absorptions_to_join_attack = { spores = 0 },
        ai_settings = { allow_try_return_to_spawner = false, destroy_when_commands_fail = false, join_attacks = false },
        radar_range = 0,
        vision_distance = 24,
        movement_speed = mad and 0.184 or 0.17,           -- mad (round 7): +8%
        distance_per_frame = S.skitter_run.distance_per_frame or 0.11,
        rotation_speed = 0.05,
        distraction_cooldown = 120,
        min_pursue_time = 600,
        max_pursue_distance = 40,
        impact_category = "organic",
        light = { intensity = mad and 0.5 or 0.35, size = mad and 4 or 3.5, color = { 1.0, 0.35, 0.72 }, minimum_darkness = 0.2 },
        -- calm: a slow pink breath; mad: hotter, a fast flicker and spores puffing
        stateless_visualisation = {
            { count = 1, render_layer = "object",
              animation = { filename = "__alien-wildlife-enemies__/graphics/gleba/fx/pulse.png", size = 128, frame_count = 8, line_length = 8,
                  animation_speed = mad and 0.5 or 0.1, scale = 0.3, shift = { 0, -0.35 },
                  frame_sequence = mad and { 1, 4, 2, 6, 3, 8, 5, 7 } or nil,
                  tint = mad and { 1.0, 0.45, 0.8, 0.55 } or { 0.6, 0.2, 0.45, 0.3 }, blend_mode = "additive", draw_as_glow = true } },
            mad and { period = 14, probability = 0.8, count = 1, render_layer = "object",
              animation = { filename = "__alien-wildlife-enemies__/graphics/gleba/fx/glob.png", size = 48, frame_count = 4, line_length = 4,
                  animation_speed = 0.25, scale = 0.12, shift = { 0, -0.4 }, tint = { 1.0, 0.5, 0.85, 0.8 }, blend_mode = "additive", draw_as_glow = true },
              offset_x = { -0.2, 0.2 }, offset_y = { -0.1, 0.2 }, speed_y = { -0.012, -0.004 },
              begin_scale = 1, end_scale = 0.2, fade_out_progress_duration = 0.6 } or nil,
        },
        damaged_trigger_effect = { type = "create-entity", entity_name = "gleba-enemy-damaged-explosion",
            offset_deviation = { { -0.2, -0.2 }, { 0.2, 0.2 } } },
        dying_explosion = "awe-gleba-skitterer-pop",
        corpse = "awe-gleba-skitterer-corpse",
        dying_sound = with_aggregation(FS.skitterer.death, 2),
        working_sound = FS.voice("skitterer", mad, 8),
        warcry = with_aggregation(FS.skitterer.aggro, 2),
        run_animation = anim("run", 1, mad),
        attack_parameters = {
            type = "projectile",
            ammo_category = "melee",
            cooldown = mad and 28 or 32,                   -- mad: x 0.88
            cooldown_deviation = 0.15,
            range = 0.9,
            range_mode = "bounding-box-to-bounding-box",
            ammo_type = {
                target_type = "entity",
                action = { type = "direct", action_delivery = { type = "instant", target_effects = {
                    { type = "damage", damage = { amount = 14, type = "awe-wildlife" } },
                } } },
            },
            sound = with_aggregation(mad and FS.skitterer.attack_mad or FS.skitterer.attack, 3),
            animation = anim("attack", 0.4, mad),
        },
    }
    end
    add(skitterer(false))
    add(skitterer(true))
end

data:extend(protos)

-- the flyer (round 4)
require("prototypes.gleba_fly")
