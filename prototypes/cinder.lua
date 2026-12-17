-- Vulcanus's wave enemy and flyer.
--
--   * Cinder Mite: a black-glass tick whose engorged abdomen is a cracked
--     lava crust breathing light. Real units in two twins, swapped by
--     scripts/creatures/cinder.lua: "awe-cinder-mite-calm" (dull red seams, slow,
--     idle chitter) and "awe-cinder-mite" (flaring seams, ember sparks,
--     fast, warcry). Burning bite: awe-wildlife damage, an ember spray and a
--     short scorch flame. Death: a magma pop, a husk and a slag puddle that
--     cools to black.
--   * Emberwing: a moth of black glass with molten wings. Flying units (no
--     collision layers: over walls, rock and pillars), drawn 1.2 tiles up
--     with the shadow on the floor; ordinary turrets shoot them. Spits magma
--     gobs (awe-wildlife splash). Same calm/aggressive twins.
--
-- All their damage is awe-wildlife (prototypes/damage.lua);
-- a host may make its walls immune. Voices: FS.cindermite, FS.emberwing.
-- Sheets: dev/blender/cinder/ (build.py writes
-- cinder_sprites.lua, fxgen.py the fx-*.png). Design sheet: the media
-- folder's cinder/design.md.
if not mods["space-age"] then return end

local S = require("prototypes.cinder_sprites")
-- the Cinder Mite's HD sheets replace its old ones (dev/blender/hd/cinder-mite/build_hd.py)
for k, v in pairs(require("prototypes.hd.cinder-mite")) do S[k] = v end
local FS = require("prototypes.sounds")
local FP = require("prototypes.footsteps")   -- walking_sound + run-frame positions (steps and wingbeats)
local G = "__alien-wildlife-enemies__/graphics/cinder/"

local EMBER = { 1.0, 0.42, 0.1 }
local protos = {}
local function add(p) protos[#protos + 1] = p end

local function sheet(m, extra)
    if not m then return nil end
    local t = { width = m.width, height = m.height, line_length = m.line_length, direction_count = m.direction_count,
        shift = m.shift, scale = m.scale, usage = "enemy" }
    if m.frame_count and m.frame_count > 1 then t.frame_count = m.frame_count end
    if #m.filenames > 1 then
        t.filenames = {}
        for i, f in pairs(m.filenames) do t.filenames[i] = (m.dir or G) .. f end
        t.lines_per_file = m.lines_per_file
    else
        t.filename = (m.dir or G) .. m.filenames[1]
    end
    for k, v in pairs(extra or {}) do t[k] = v end
    return t
end

-- colour, glow (calm or aggressive), shadow
local function anim(prefix, key, speed, glow)
    local base = prefix .. "_" .. key
    local layers = { sheet(S[base], { animation_speed = speed }) }
    local g = S[base .. "_" .. (glow or "glow")]
    if g then layers[#layers + 1] = sheet(g, { animation_speed = speed, draw_as_glow = true, blend_mode = "additive" }) end
    if S[base .. "_shadow"] then layers[#layers + 1] = sheet(S[base .. "_shadow"], { animation_speed = speed, draw_as_shadow = true }) end
    return { layers = layers }
end

-- Round 7, "faster when mad": the aggressive twin moves 8% faster and bites
-- or spits with a 12% shorter cooldown; its glow sheets are a notch hotter
-- (build.py), its light brighter, and a heat-haze layer with rising embers
-- pulses around it (fx-haze-<frames>.png, same frames in every direction).
local MAD_SPEED, MAD_COOLDOWN = 1.08, 0.88
local function with_haze(a, frames, speed, shift, hd)
    local l = { filename = G .. "fx-haze-" .. frames .. ".png", width = 48, height = 48, frame_count = frames, line_length = frames,
        direction_count = 16, scale = 1.4, animation_speed = speed, draw_as_glow = true, blend_mode = "additive", usage = "enemy",
        shift = shift }
    if hd then   -- an HD haze sheet (64 px per tile at scale 0.5), e.g. S.mite_haze
        l.filename, l.width, l.height, l.scale = S.mite_dir .. hd.filename, hd.size, hd.size, hd.scale
    end
    table.insert(a.layers, l)
    return a
end

local function aggregated(def, n)
    local d = table.deepcopy(def)
    d.aggregation = { max_count = n or 2, remove = true, count_already_playing = true }
    return d
end

local function fx_anim(file, size, frames, line, speed, extra)
    local t = { filename = G .. file, width = size, height = size, frame_count = frames, line_length = line or frames,
        animation_speed = speed or 0.5, scale = 0.5 }
    for k, v in pairs(extra or {}) do t[k] = v end
    return t
end

-- ── effects ────────────────────────────────────────────────────────────────
local function particles(name, n, speed, vz, extra)
    if not data.raw["optimized-particle"][name] then return nil end
    local t = {
        type = "create-particle", particle_name = name, repeat_count = n, repeat_count_deviation = math.floor(n / 3),
        initial_height = 0.2, initial_height_deviation = 0.15, speed_from_center = speed, speed_from_center_deviation = speed * 0.6,
        initial_vertical_speed = vz, initial_vertical_speed_deviation = vz * 0.5, offset_deviation = { { -0.3, -0.3 }, { 0.3, 0.3 } },
        frame_speed = 1, frame_speed_deviation = 0.3,
    }
    for k, v in pairs(extra or {}) do t[k] = v end
    return t
end

local function list(...)
    local out = {}
    for _, v in pairs({ ... }) do if v then out[#out + 1] = v end end
    return out
end

local function explosion(name, animations, effects, light, sound, extra)
    local e = {
        type = "explosion", name = name, hidden = true, flags = { "not-on-map", "placeable-off-grid" },
        animations = animations or { { filename = "__core__/graphics/empty.png", size = 1, frame_count = 1 } },
        light = light, sound = sound,
        light_intensity_factor_initial = 1, light_intensity_factor_final = 0, light_size_factor_initial = 0.7, light_size_factor_final = 1.1,
        created_effect = effects and #effects > 0 and { type = "direct", action_delivery = { type = "instant", target_effects = effects } } or nil,
    }
    for k, v in pairs(extra or {}) do e[k] = v end
    add(e)
end

local LAVA_S, LAVA_B = "vulcanus-lava-particle-long-life-small", "vulcanus-lava-particle-long-life-big"
local STONE_S, STONE_M = "vulcanus-stone-particle-small", "vulcanus-stone-particle-medium"

-- burning bite: an ember spray and a flash at the target
explosion("awe-cinder-bite", { fx_anim("fx-pop.png", 128, 10, 5, 0.9, { scale = 0.22, draw_as_glow = true, blend_mode = "additive" }) },
    list(particles(LAVA_S, 5, 0.04, 0.06), particles("spark-particle", 4, 0.05, 0.05)),
    { intensity = 0.5, size = 3, color = EMBER })
-- magma pop on death
explosion("awe-cinder-pop", { fx_anim("fx-pop.png", 128, 10, 5, 0.45, { scale = 0.55, draw_as_glow = true, blend_mode = "additive" }) },
    list(particles(LAVA_S, 14, 0.06, 0.09), particles(LAVA_B, 3, 0.04, 0.08), particles(STONE_S, 6, 0.05, 0.07)),
    { intensity = 0.9, size = 7, color = EMBER })
-- the slag puddle cooling from orange to black (~5 s)
explosion("awe-cinder-slag", { {
    layers = {
        fx_anim("fx-slag-color.png", 128, 8, 8, 0.028, { scale = 0.4 }),
        fx_anim("fx-slag-glow.png", 128, 8, 8, 0.028, { scale = 0.4, draw_as_glow = true, blend_mode = "additive" }),
    } } }, nil, { intensity = 0.45, size = 4, color = EMBER },
    nil, { render_layer = "lower-object-above-shadow", fade_out_duration = 60 })
-- out of the basalt: stone, lava and a flash of the fissure
explosion("awe-cinder-breach", { fx_anim("fx-fissure.png", 128, 8, 8, 0.6, { scale = 0.6, draw_as_glow = true, blend_mode = "additive" }) },
    list(particles(STONE_M, 6, 0.06, 0.08), particles(STONE_S, 10, 0.07, 0.09), particles(LAVA_S, 8, 0.05, 0.09)),
    { intensity = 0.7, size = 6, color = EMBER })
-- back into the rock
explosion("awe-cinder-burrow", nil, list(particles(STONE_S, 8, 0.05, 0.07), particles(LAVA_S, 3, 0.03, 0.05)),
    { intensity = 0.3, size = 3, color = EMBER })
-- the emberwing's gob splashes
explosion("awe-emberwing-splash", { fx_anim("fx-pop.png", 128, 10, 5, 0.6, { scale = 0.35, draw_as_glow = true, blend_mode = "additive" }) },
    list(particles(LAVA_S, 8, 0.05, 0.07)), { intensity = 0.6, size = 4, color = EMBER })
-- an emberwing drops out of / climbs back into the ceiling
explosion("awe-emberwing-vent", { fx_anim("fx-vent.png", 128, 8, 8, 0.25, { scale = 0.7, draw_as_glow = true, blend_mode = "additive", shift = { 0, -0.6 } }) },
    list(particles(LAVA_S, 4, 0.02, 0.02, { initial_height = 2.0 })), { intensity = 0.5, size = 6, color = EMBER })

-- script render animations (drawn only near a player)
add({ type = "animation", name = "awe-cinder-halo", filename = G .. "fx-halo.png", size = 64, frame_count = 16, line_length = 8,
    scale = 0.9, blend_mode = "additive", draw_as_glow = true })
add({ type = "animation", name = "awe-cinder-fissure", filename = G .. "fx-fissure.png", size = 128, frame_count = 8, line_length = 8,
    scale = 0.6, blend_mode = "additive", draw_as_glow = true })
add({ type = "animation", name = "awe-emberwing-vent-glow", filename = G .. "fx-vent.png", size = 128, frame_count = 8, line_length = 8,
    scale = 0.7, blend_mode = "additive", draw_as_glow = true })

-- a short, small scorch flame where a bite or a gob lands (awe-wildlife)
local flame = data.raw.fire and data.raw.fire["fire-flame"]
if flame then
    local f = table.deepcopy(flame)
    f.name = "awe-cinder-scorch"
    f.damage_per_tick = { amount = 6 / 60, type = "awe-wildlife" }
    f.spawn_entity = nil
    f.maximum_spread_count = 0
    f.initial_lifetime = 100
    f.lifetime_increase_by = 0
    f.maximum_lifetime = 100
    f.emissions_per_second = nil
    f.on_fuel_added_action = nil
    f.burnt_patch_lifetime = 600
    local function shrink(t, seen)
        seen = seen or {}
        if type(t) ~= "table" or seen[t] then return end
        seen[t] = true
        if t.filename or t.filenames or t.stripes then t.scale = (t.scale or 1) * 0.45 end
        for _, v in pairs(t) do shrink(v, seen) end
    end
    shrink(f.pictures)
    shrink(f.smoke_source_pictures)
    if f.working_sound then f.working_sound = nil end
    add(f)
end

-- ── Cinder Mite ────────────────────────────────────────────────────────────
local MITE_ICON = "__space-age__/graphics/icons/small-demolisher.png"
if S.mite_run then
    add({
        type = "corpse",
        name = "awe-cinder-mite-corpse",
        icon = MITE_ICON,
        hidden = true,
        flags = { "placeable-neutral", "placeable-off-grid", "not-on-map" },
        selection_box = { { -0.5, -0.5 }, { 0.5, 0.5 } },
        selectable_in_game = false,
        dying_speed = 0.025,
        time_before_removed = 60 * 40,
        subgroup = "corpses",
        order = "c[corpse]-d[awe-cinder-mite]",
        final_render_layer = "lower-object-above-shadow",
        animation = anim("mite", "death", 1),
    })

    local function mite(name, calm)
        return {
            type = "unit",
            name = name,
            icon = MITE_ICON,
            subgroup = "enemies",
            order = calm and "vulcanus-z-awe-cinder-mite-calm" or "vulcanus-z-awe-cinder-mite",
            hidden_in_factoriopedia = calm or nil,
            flags = { "placeable-player", "placeable-enemy", "placeable-off-grid", "not-repairable", "breaths-air" },
            max_health = 75,
            healing_per_tick = 0.01,
            resistances = {
                { type = "fire", percent = 90 },
                { type = "acid", percent = 20 },
                { type = "physical", decrease = 1, percent = 10 },
                { type = "awe-wildlife", percent = 100 },
            },
            collision_box = { { -0.3, -0.3 }, { 0.3, 0.3 } },
            selection_box = { { -0.7, -0.8 }, { 0.7, 0.55 } },
            sticker_box = { { -0.45, -0.45 }, { 0.45, 0.45 } },
            collision_mask = { layers = { player = true, train = true, is_object = true }, not_colliding_with_itself = true },
            absorptions_to_join_attack = {},
            ai_settings = { allow_try_return_to_spawner = false, destroy_when_commands_fail = false, join_attacks = false },
            radar_range = 0,
            vision_distance = 22,
            movement_speed = calm and 0.055 or 0.16 * MAD_SPEED,
            distance_per_frame = 0.11,
            rotation_speed = 0.06,
            distraction_cooldown = 120,
            min_pursue_time = 600,
            max_pursue_distance = 30,
            impact_category = "organic",
            light = calm and { intensity = 0.25, size = 2.6, color = { 1.0, 0.3, 0.06 }, minimum_darkness = 0.2 }
                or { intensity = 0.6, size = 4.4, color = { 1.0, 0.5, 0.14 }, minimum_darkness = 0.15 },
            damaged_trigger_effect = { type = "create-entity", entity_name = "awe-cinder-bite", offset_deviation = { { -0.2, -0.2 }, { 0.2, 0.2 } }, probability = 0.3 },
            dying_explosion = "awe-cinder-pop",
            dying_trigger_effect = { { type = "create-entity", entity_name = "awe-cinder-slag" } },
            corpse = "awe-cinder-mite-corpse",
            dying_sound = aggregated(FS.cindermite.death, 3),
            working_sound = FS.voice("cindermite", not calm, 7),
            warcry = aggregated(FS.cindermite.aggro, 2),
            walking_sound = FP.cindermite.walking_sound, running_sound_animation_positions = FP.cindermite.positions,
            run_animation = calm and anim("mite", "run", 1, "glowcalm")
                or with_haze(anim("mite", "run", 1, "glow"), S.mite_run.frame_count, 1, { 0, -0.15 }, S.mite_haze),
            attack_parameters = {
                type = "projectile",
                ammo_category = "melee",
                cooldown = calm and 34 or math.floor(34 * MAD_COOLDOWN + 0.5),
                cooldown_deviation = 0.15,
                range = 0.8,
                range_mode = "bounding-box-to-bounding-box",
                ammo_type = {
                    target_type = "entity",
                    action = { type = "direct", action_delivery = { type = "instant", target_effects = list(
                        { type = "damage", damage = { amount = 11, type = "awe-wildlife" } },
                        { type = "create-entity", entity_name = "awe-cinder-bite" },
                        flame and { type = "create-fire", entity_name = "awe-cinder-scorch", probability = 0.25 } or nil
                    ) } },
                },
                sound = aggregated(calm and FS.cindermite.attack or FS.cindermite.attack_mad, 3),
                animation = anim("mite", "attack", 0.42),
            },
        }
    end
    add(mite("awe-cinder-mite", false))
    add(mite("awe-cinder-mite-calm", true))
end

-- ── Emberwing ──────────────────────────────────────────────────────────────
local EW_ICON = "__space-age__/graphics/icons/small-demolisher.png"
-- HD sheets and their layers: prototypes/hd/emberwing.lua (dev/blender/hd/emberwing/build_hd.py)
local EWH = require("prototypes.hd.emberwing")
local H = EWH.height or 1.4
if EWH.run then
    -- The spit, made to be seen: a wind-up in the attack frames (magma wells
    -- up white-hot in the mouth, the head thrusts), a muzzle flash at the
    -- mouth, an arcing molten stream (the vanilla spitter's mechanics, own
    -- textures: a gob about a tile wide with a glowing spine, an ember and
    -- smoke trail, its own light), then a splash of droplets, a flash and a
    -- glowing scorch that cools over a few seconds. All in prototypes.
    add({ type = "trivial-smoke", name = "awe-emberwing-ember",
        animation = { filename = G .. "fx-ember.png", size = 32, frame_count = 1, scale = 0.32, blend_mode = "additive", draw_as_glow = true },
        duration = 36, fade_in_duration = 0, fade_away_duration = 26, start_scale = 1.0, end_scale = 0.25,
        affected_by_wind = false, movement_slow_down_factor = 0.92, render_layer = "smoke", show_when_smoke_off = true, cyclic = true })
    local smoke_src = { { name = "awe-emberwing-ember", frequency = 0.9, position = { 0, 0 }, starting_frame_deviation = 0 } }
    if data.raw["trivial-smoke"]["soft-fire-smoke"] then
        smoke_src[#smoke_src + 1] = { name = "soft-fire-smoke", frequency = 0.12, position = { 0, 0 }, starting_frame_deviation = 60 }
    end
    explosion("awe-emberwing-muzzle", { fx_anim("fx-pop.png", 128, 10, 5, 0.9, { scale = 0.3, draw_as_glow = true, blend_mode = "additive", shift = { 0, -H } }) },
        list(particles(LAVA_S, 5, 0.03, 0.02, { initial_height = H }), particles("spark-particle", 5, 0.05, 0.03, { initial_height = H })),
        { intensity = 0.8, size = 4, color = EMBER })
    explosion("awe-emberwing-impact", { fx_anim("fx-pop.png", 128, 10, 5, 0.5, { scale = 0.5, draw_as_glow = true, blend_mode = "additive" }) },
        list(particles(LAVA_S, 14, 0.06, 0.08), particles(LAVA_B, 3, 0.04, 0.07), particles("spark-particle", 6, 0.06, 0.06)),
        { intensity = 1.0, size = 6, color = EMBER })
    local function strip_anim(file, w, h, extra)
        local t = { filename = G .. file, width = w, height = h, frame_count = 8, line_length = 8, scale = 0.5, priority = "high", animation_speed = 1 }
        for k, v in pairs(extra or {}) do t[k] = v end
        return t
    end
    add({
        type = "stream",
        name = "awe-emberwing-spit",
        flags = { "not-on-map" },
        hidden = true,
        particle_buffer_size = 40,
        particle_spawn_interval = 1,
        particle_spawn_timeout = 5,
        particle_vertical_acceleration = 0.0045,
        particle_horizontal_speed = 0.24,
        particle_horizontal_speed_deviation = 0.02,
        particle_start_alpha = 1,
        particle_end_alpha = 1,
        particle_start_scale = 1,
        particle_alpha_per_part = 0.85,
        particle_scale_per_part = 0.8,
        particle_loop_frame_count = 8,
        particle_fade_out_duration = 2,
        particle_loop_exit_threshold = 0.25,
        target_initial_position_only = true,
        smoke_sources = smoke_src,
        progress_to_create_smoke = 0.03,
        stream_light = { intensity = 0.7, size = 3.5, color = EMBER },
        ground_light = { intensity = 0.35, size = 3, color = EMBER },
        initial_action = {
            { type = "direct", action_delivery = { type = "instant", target_effects = list(
                { type = "create-entity", entity_name = "awe-emberwing-impact" },
                { type = "create-entity", entity_name = "awe-cinder-slag" },
                { type = "play-sound", sound = aggregated(FS.emberwing.attack, 3) },
                flame and { type = "create-fire", entity_name = "awe-cinder-scorch", probability = 0.35 } or nil
            ) } },
            { type = "area", radius = 1.2, force = "enemy", ignore_collision_condition = true, action_delivery = { type = "instant",
                target_effects = { { type = "damage", damage = { amount = 14, type = "awe-wildlife" } } } } },
        },
        particle = strip_anim("fx-stream-head.png", 96, 96, { draw_as_glow = true }),
        spine_animation = strip_anim("fx-stream-tail.png", 128, 32, { draw_as_glow = true }),
        shadow = strip_anim("fx-stream-shadow.png", 96, 96, { draw_as_shadow = true }),
        oriented_particle = true,
        shadow_scale_enabled = true,
    })
    -- where the stream leaves the mouth, per orientation (flying H tiles up)
    local function mouth_shifts()
        local out = {}
        for i = 0, 15 do
            local a = 2 * math.pi * i / 16
            out[#out + 1] = { i / 16, { math.sin(a) * 0.35, -math.cos(a) * 0.25 - H } }
        end
        return out
    end
    if EWH.death then
        add({
            type = "corpse",
            name = "awe-emberwing-corpse",
            icon = EW_ICON,
            hidden = true,
            flags = { "placeable-neutral", "placeable-off-grid", "not-on-map" },
            selection_box = { { -0.5, -0.5 }, { 0.5, 0.5 } },
            selectable_in_game = false,
            dying_speed = 0.03,
            time_before_removed = 60 * 40,
            subgroup = "corpses",
            order = "c[corpse]-d[awe-emberwing]",
            final_render_layer = "lower-object-above-shadow",
            animation = EWH.anim("death", 1),
        })
    end

    local function wing(name, calm)
        return {
            type = "unit",
            name = name,
            icon = EW_ICON,
            subgroup = "enemies",
            order = calm and "vulcanus-z-awe-emberwing-calm" or "vulcanus-z-awe-emberwing",
            hidden_in_factoriopedia = calm or nil,
            flags = { "placeable-player", "placeable-enemy", "placeable-off-grid", "not-repairable", "breaths-air" },
            max_health = 120,
            healing_per_tick = 0.01,
            resistances = {
                { type = "fire", percent = 90 },
                { type = "acid", percent = 20 },
                { type = "awe-wildlife", percent = 100 },
            },
            -- airborne: no collision layers at all (over walls, rock, pillars)
            collision_box = { { -0.2, -0.2 }, { 0.2, 0.2 } },
            collision_mask = { layers = {}, not_colliding_with_itself = true },
            selection_box = { { -1.0, -H - 0.5 }, { 1.0, -H + 0.45 } },
            hit_visualization_box = { { -0.4, -H - 0.3 }, { 0.4, -H + 0.3 } },
            sticker_box = { { -0.4, -H - 0.3 }, { 0.4, -H + 0.3 } },
            render_layer = "air-object",
            absorptions_to_join_attack = {},
            ai_settings = { allow_try_return_to_spawner = false, destroy_when_commands_fail = false, join_attacks = false },
            radar_range = 0,
            vision_distance = 24,
            movement_speed = calm and 0.06 or 0.13 * MAD_SPEED,
            distance_per_frame = 0.22,
            rotation_speed = 0.05,
            distraction_cooldown = 180,
            min_pursue_time = 600,
            max_pursue_distance = 26,
            impact_category = "organic",
            light = calm and { intensity = 0.3, size = 3.5, color = { 1.0, 0.3, 0.06 }, shift = { 0, -H }, minimum_darkness = 0.2 }
                or { intensity = 0.72, size = 6.0, color = { 1.0, 0.5, 0.14 }, shift = { 0, -H }, minimum_darkness = 0.15 },
            dying_explosion = "awe-cinder-pop",
            dying_trigger_effect = { { type = "create-entity", entity_name = "awe-cinder-slag" } },
            corpse = EWH.death and "awe-emberwing-corpse" or nil,
            dying_sound = aggregated(FS.emberwing.death, 3),
            working_sound = FS.voice("emberwing", not calm, 6),
            warcry = aggregated(FS.emberwing.aggro, 2),
            walking_sound = FP.emberwing.walking_sound, running_sound_animation_positions = FP.emberwing.positions,
            run_animation = calm and EWH.anim("run", 1, "glowcalm")
                or EWH.anim("run", 1, "glow", true),   -- with its own HD heat haze
            attack_parameters = {
                type = "stream",
                ammo_category = "biological",
                cooldown = calm and 80 or math.floor(80 * MAD_COOLDOWN + 0.5),
                cooldown_deviation = 0.2,
                warmup = 14,
                range = 7,
                min_attack_distance = 4.5,
                projectile_creation_parameters = mouth_shifts(),
                use_shooter_direction = true,
                lead_target_for_projectile_speed = 0.24,
                ammo_type = {
                    action = {
                        { type = "direct", action_delivery = { type = "stream", stream = "awe-emberwing-spit" } },
                        { type = "direct", action_delivery = { type = "instant",
                            source_effects = { { type = "create-entity", entity_name = "awe-emberwing-muzzle" } } } },
                    },
                },
                sound = aggregated(calm and FS.emberwing.attack or FS.emberwing.attack_mad, 3),
                animation = EWH.anim("attack", 0.35),
            },
        }
    end
    add(wing("awe-emberwing", false))
    add(wing("awe-emberwing-calm", true))
end

data:extend(protos)
