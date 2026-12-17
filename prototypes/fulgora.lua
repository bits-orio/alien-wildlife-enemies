-- Fulgora wildlife: Scrap Mimic, Scrap Skitter,
-- Arc Wraith, the decoy scrap heaps, and their effects. Design sheet:
-- the fulgora media folder's v3/design.md. Sprites are Blender renders
-- (dev/blender/fulgora/fl3_*.py); their sheet layout
-- comes from the generated fulgora_sprites.lua.
--
-- Built for CPU first: as much as possible is done by the engine.
--   * A dormant mimic is an enemy `turret` (like a worm): the engine wakes it
--     when something comes close (preparing_animation = the unfold,
--     preparing_sound = its aggro voice); its first "attack" fires a script
--     trigger that swaps it for the walking unit.
--   * Passive and aggressive looks are separate prototypes sharing the same
--     colour and shadow sheets (calm/aggressive glow and light layers).
--   * Pulsing light comes from draw_as_light layers baked per frame.
--   * The wraith's strike is engine-driven: a charge-up in its attack frames,
--     a discharge burst at its heart (source_effects), a thick bolt, and a
--     flash, sparks and scorch at whatever it hits; the chain on to the next
--     machines is scripted per strike (bounded, never onto walls). Every hit
--     deals "awe-wildlife" damage, which a host may make its walls
--     resist fully (damage_final.lua).
if not mods["space-age"] then return end

local SP = require("prototypes.fulgora_sprites")
local FS = require("prototypes.sounds")
local G = "__alien-wildlife-enemies__/graphics/fulgora/"
local DMG = "awe-wildlife"
local VIOLET = { 0.55, 0.3, 1.0 }
local WB = { 0.78, 0.88, 1.0 }

-- ── sprite helpers ─────────────────────────────────────────────────────────
-- Draw size per creature (the renders are 1 tile = 1 tile; in game the mimic
-- should loom over a big biter). `cur` is the multiplier for the layers being
-- built; it scales sprites only, never video memory.
local SIZE = { mimic = 1.25, skitter = 1.35, wraith = 1.3 }
local cur = 1
local function sh(e) return { e.shift[1] * cur, e.shift[2] * cur } end
local function files(e)
    local t = {}
    for i, f in pairs(e.files) do t[i] = G .. f end
    return t
end

local function rot(e, extra)
    if not e then return nil end
    local l = {
        filenames = files(e), lines_per_file = e.lines_per_file, slice = e.line_length, line_length = e.line_length,
        width = e.width, height = e.height, shift = sh(e), frame_count = e.frame_count,
        direction_count = e.direction_count, scale = e.scale * cur,
    }
    for k, v in pairs(extra or {}) do l[k] = v end
    return l
end

local function scaled_tint(c, k) return { c[1] * k, c[2] * k, c[3] * k, 1 } end

-- RotatedAnimation layers: colour, shadow, glow (additive) and light.
-- glow: "glow" (aggressive) or "glowcalm"; light_k dims the light layer.
local function rotated(set, speed, glow, light_k, light_tint, glow_tint)
    local layers = {
        rot(set.color, { animation_speed = speed }),
        rot(set.shadow, { animation_speed = speed, draw_as_shadow = true }),
    }
    if glow and set[glow] then
        layers[#layers + 1] = rot(set[glow], { animation_speed = speed, draw_as_glow = true, blend_mode = "additive", tint = glow_tint })
    end
    if set.light and (light_k or 1) > 0 then
        layers[#layers + 1] = rot(set.light, { animation_speed = speed, draw_as_light = true,
            tint = scaled_tint(light_tint or set.light.color, light_k or 1) })
    end
    return { layers = layers }
end

-- Round 7, the anger cue: sparks crackling over the plates, an extra layer on
-- the mad twins only (one row of 8 frames reused for every direction; the
-- frame_sequence stretches it to the animation's own frame count).
local function mad(anim, set, scale, shift)
    local n, dirs = set.color.frame_count, set.color.direction_count
    local names, fs = {}, {}
    for i = 1, dirs do names[i] = G .. "v3-fx-crackle.png" end
    for i = 1, n do fs[i] = (i - 1) % 8 + 1 end
    local speed = anim.layers[1].animation_speed
    table.insert(anim.layers, {
        filenames = names, lines_per_file = 1, line_length = 8, width = 96, height = 96, frame_count = 8,
        frame_sequence = fs, direction_count = dirs, scale = scale * cur, shift = { shift[1] * cur, shift[2] * cur },
        animation_speed = speed, draw_as_glow = true, blend_mode = "additive",
    })
    return anim
end
local CALM_GLOW = { 0.72, 0.68, 0.8, 1 }   -- calm twins' glow a notch cooler and dimmer

-- Plain Animation of one heap variant (fold / dormant sheets).
local function var(e, i, extra)
    if not e then return nil end
    local l = {
        filename = G .. e.variants[i], width = e.width, height = e.height, shift = sh(e),
        frame_count = e.frame_count, line_length = e.line_length, scale = e.scale * cur,
    }
    for k, v in pairs(extra or {}) do l[k] = v end
    return l
end

local function variant_anim(set, i, extra, glow, light_k)
    local layers = {
        var(set.color, i, extra),
        var(set.shadow, i, extra) ,
    }
    layers[2].draw_as_shadow = true
    if glow and set.glow then
        local g = var(set.glow, i, extra)
        g.draw_as_glow, g.blend_mode = true, "additive"
        layers[#layers + 1] = g
    end
    if set.light and (light_k or 1) > 0 then
        local l = var(set.light, i, extra)
        l.draw_as_light, l.tint = true, scaled_tint(set.light.color, light_k or 1)
        layers[#layers + 1] = l
    end
    return { layers = layers }
end

local function seq(a, b)
    local t = {}
    local step = a <= b and 1 or -1
    for i = a, b, step do t[#t + 1] = i end
    return t
end

local function fx(file, size, frames, line, scale, speed, extra)
    local a = { filename = G .. file, width = size, height = size, frame_count = frames, line_length = line,
        scale = scale, animation_speed = speed, draw_as_glow = true, blend_mode = "additive" }
    for k, v in pairs(extra or {}) do a[k] = v end
    return a
end

local function sv(list)
    return { variations = list.variations, aggregation = { max_count = 2, remove = true } }
end

local AI = { destroy_when_commands_fail = false, allow_try_return_to_spawner = false, do_separation = true }
local proto = {}

-- ── particles and effects ──────────────────────────────────────────────────
-- Painted scrap shards: the vanilla scrap ore art, small.
local shard_pics, shard_shadows = {}, {}
for i = 0, 7 do
    shard_pics[#shard_pics + 1] = { filename = "__space-age__/graphics/entity/scrap/scrap.png", size = 128, x = i * 128, y = 7 * 128, scale = 0.16 }
    shard_shadows[#shard_shadows + 1] = { filename = "__space-age__/graphics/entity/scrap/scrap.png", size = 128, x = i * 128, y = 7 * 128,
        scale = 0.16, tint = { 0, 0, 0, 0.6 }, shift = { 0.06, 0.03 } }
end
proto[#proto + 1] = {
    type = "optimized-particle", name = "awe-scrap-shard-particle",
    life_time = 60 * 8, fade_away_duration = 60,
    render_layer = "projectile", render_layer_when_on_ground = "corpse",
    pictures = shard_pics, shadows = shard_shadows,
    movement_modifier_when_on_ground = 0, vertical_acceleration = -0.008,
}

local function shards(n, speed)
    return { type = "create-particle", repeat_count = n, particle_name = "awe-scrap-shard-particle",
        offset_deviation = { { -0.6, -0.5 }, { 0.6, 0.5 } }, initial_height = 0.6, initial_height_deviation = 0.4,
        initial_vertical_speed = 0.09, initial_vertical_speed_deviation = 0.05,
        speed_from_center = speed or 0.06, speed_from_center_deviation = 0.04 }
end

local function explosion(name, anims, light, created, sound)
    return {
        type = "explosion", name = name, flags = { "not-on-map" }, hidden = true,
        subgroup = "explosions", height = 0, animations = anims, light = light,
        created_effect = created and { type = "direct", action_delivery = { type = "instant", target_effects = created } } or nil,
        sound = sound,
    }
end

-- The crusher's discharge on the floor.
proto[#proto + 1] = explosion("awe-mimic-slam", { fx("v3-fx-slam.png", 224, 12, 12, 0.5, 0.45) },
    { intensity = 0.9, size = 9, color = WB })
-- Mimic death burst: flash, arcs, painted shards flying.
proto[#proto + 1] = explosion("awe-scrap-mimic-burst", { fx("v3-fx-burst.png", 176, 16, 16, 1.0, 0.4) },
    { intensity = 1, size = 16, color = VIOLET }, { shards(16, 0.07) })
-- Skitter bite and skitter death.
proto[#proto + 1] = explosion("awe-skitter-zap", { fx("v3-fx-zap.png", 96, 8, 8, 0.5, 0.5) }, { intensity = 0.5, size = 3, color = WB })
proto[#proto + 1] = explosion("awe-skitter-pop", { fx("v3-fx-zap.png", 96, 8, 8, 0.7, 0.35) }, { intensity = 0.7, size = 5, color = VIOLET },
    { shards(3, 0.04) })
-- Wraith death: the rendered implosion plus a shock ring; its scrap crown drops.
cur = SIZE.wraith
do
    local d = SP.wraith_death
    local layers = {}
    for _, k in pairs({ "color", "glow" }) do
        local e = d and d[k]
        if e then
            layers[#layers + 1] = { filename = G .. e.files[1], width = e.width, height = e.height, frame_count = e.frame_count,
                line_length = e.line_length, shift = sh(e), scale = e.scale * cur, animation_speed = 0.4,
                draw_as_glow = k == "glow" or nil, blend_mode = k == "glow" and "additive" or nil }
        end
    end
    layers[#layers + 1] = fx("v3-fx-ring.png", 192, 18, 18, 1.0, 0.4)
    proto[#proto + 1] = explosion("awe-arc-wraith-death", { { layers = layers } }, { intensity = 1, size = 18, color = WB }, { shards(5, 0.05) })
end
-- Timers for the script (an explosion lives exactly frame_count / speed
-- ticks; on_object_destroyed reports its end): arming, demo steps.
for _, n in pairs({ 30, 60, 480 }) do
    proto[#proto + 1] = explosion("awe-fulgora-timer-" .. n,
        { { filename = "__core__/graphics/empty.png", size = 1, frame_count = 1, animation_speed = 1 / n } })
end

-- ── Scrap Mimic ────────────────────────────────────────────────────────────
cur = SIZE.mimic
local MIMIC_RES = {
    { type = "physical", decrease = 4, percent = 30 },
    { type = "electric", percent = 60 },
    { type = "explosion", percent = 20 },
    { type = "laser", percent = 20 },
    { type = "acid", percent = 10 },
}
-- Mad (hunting) and calm (settling, about to fold back into a heap) twins:
-- mad strikes 12 % sooner and walks 8 % faster, glows hotter, its pulse runs
-- faster, and sparks crackle over its plates.
local function mimic_unit(name, calm)
    local k = calm and 1 or 0.88
    return {
    type = "unit",
    name = name,
    hidden_in_factoriopedia = calm or nil,
    icon = G .. "v3-mimic-icon.png", icon_size = 64,
    flags = { "placeable-player", "placeable-enemy", "placeable-off-grid", "not-repairable", "breaths-air" },
    subgroup = "enemies", order = "y-f-a",
    max_health = 900,
    healing_per_tick = 0.02,
    resistances = MIMIC_RES,
    collision_box = { { -0.8, -0.8 }, { 0.8, 0.8 } },
    selection_box = { { -1.6, -2.1 }, { 1.6, 1.2 } },
    sticker_box = { { -1.1, -1.5 }, { 1.1, 0.7 } },
    impact_category = "metal",
    attack_parameters = {
        type = "projectile",
        range = 1.8,
        cooldown = math.floor(70 * k + 0.5),
        cooldown_deviation = 0.1,
        warmup = calm and 24 or 21,   -- the slam frame (6.5 of 12) at either speed
        ammo_category = "melee",
        ammo_type = { target_type = "entity", action = { type = "direct", action_delivery = { type = "instant", target_effects = {
            { type = "damage", damage = { amount = 45, type = DMG } },
            { type = "create-explosion", entity_name = "awe-mimic-slam" },
        } } } },
        sound = sv(calm and FS.mimic.attack or FS.mimic.attack_mad),
        animation = calm and rotated(SP.mimic_attack, 0.26, "glow", 0.6, nil, CALM_GLOW)
            or mad(rotated(SP.mimic_attack, 0.26 / 0.88, "glow"), SP.mimic_attack, 1.25, { 0, -0.9 }),
        range_mode = "bounding-box-to-bounding-box",
    },
    vision_distance = 25,
    movement_speed = calm and 0.085 or 0.092,
    distance_per_frame = calm and 0.06 or 0.053,
    rotation_speed = 0.018,
    absorptions_to_join_attack = {},
    distraction_cooldown = 300,
    min_pursue_time = 10 * 60,
    max_pursue_distance = 50,
    dying_explosion = "awe-scrap-mimic-burst",
    dying_sound = sv(FS.mimic.death),
    warcry = sv(FS.mimic.aggro),
    working_sound = FS.voice("mimic", not calm, 7),   -- round 8: calm idle, mad agitated
    corpse = "awe-scrap-mimic-corpse",
    walking_sound = { variations = {
        { filename = "__space-age__/sound/entity/recycler/recycler-mechanic-1.ogg", volume = 0.3 },
        { filename = "__space-age__/sound/entity/recycler/recycler-mechanic-2.ogg", volume = 0.3 },
        { filename = "__space-age__/sound/entity/recycler/recycler-mechanic-3.ogg", volume = 0.3 },
    }, aggregation = { max_count = 2, remove = true } },
    running_sound_animation_positions = { 3, 9 },
    run_animation = calm and rotated(SP.mimic_run, 1, "glow", 0.6, nil, CALM_GLOW)
        or mad(rotated(SP.mimic_run, 1, "glow"), SP.mimic_run, 1.25, { 0, -0.75 }),
    ai_settings = AI,
    }
end
proto[#proto + 1] = mimic_unit("awe-scrap-mimic", false)
proto[#proto + 1] = mimic_unit("awe-scrap-mimic-calm", true)
proto[#proto + 1] = {
    type = "corpse",
    name = "awe-scrap-mimic-corpse",
    flags = { "placeable-neutral", "placeable-off-grid", "not-on-map" },
    hidden_in_factoriopedia = true,
    icon = G .. "v3-mimic-icon.png", icon_size = 64,
    selection_box = { { -1, -1 }, { 1, 1 } },
    selectable_in_game = false,
    subgroup = "corpses", order = "y-f-a",
    time_before_removed = 60 * 60 * 2,
    final_render_layer = "corpse",
    dying_speed = 1,
    animation = rotated(SP.mimic_death, 0.3, "glow", 0.8),
}

-- The dormant mimic: four heap rotations, each an enemy turret.
local heap_pictures = {}
for i = 1, #SP.mimic_dormant.color.variants do
    local fold = SP.mimic_fold
    local n = fold.color.frame_count
    local prepared = variant_anim(fold, i, { frame_sequence = { n }, animation_speed = 1 }, true, 1)
    proto[#proto + 1] = {
        type = "turret",
        name = "awe-scrap-mimic-dormant-" .. i,
        icon = G .. "v3-mimic-icon.png", icon_size = 64,
        flags = { "placeable-enemy", "placeable-off-grid", "not-repairable", "not-on-map" },
        hidden_in_factoriopedia = true,
        subgroup = "enemies", order = "y-f-a-" .. i,
        max_health = 900,
        resistances = MIMIC_RES,
        collision_box = { { -0.85, -0.7 }, { 0.85, 0.7 } },
        selection_box = { { -1.1, -1.0 }, { 1.1, 0.9 } },
        impact_category = "metal",
        is_military_target = false,
        call_for_help_radius = 0,
        prepare_range = 6,
        rotation_speed = 1,
        folded_animation = variant_anim(SP.mimic_dormant, i, { animation_speed = 1 }, true, 0.6),
        folded_speed = 0.06,
        folded_speed_secondary = 0.05,
        random_animation_offset = true,
        preparing_animation = variant_anim(fold, i, { animation_speed = 1 }, true, 1),
        preparing_speed = n / 50,
        preparing_sound = sv(FS.mimic.tell),   -- round 8: the boss tell as the heap unfolds
        prepared_animation = prepared,
        attacking_animation = prepared,
        folding_animation = variant_anim(fold, i, { frame_sequence = seq(n, 1), animation_speed = 1 }, true, 1),
        folding_speed = n / 50,
        working_sound = { sound = FS.mimic.idle, probability = 1 / (7 * 60), max_sounds_per_prototype = 2 },
        attack_parameters = {
            type = "projectile",
            range = 4.5,
            cooldown = 60,
            ammo_category = "melee",
            ammo_type = { target_type = "entity", action = { type = "direct", action_delivery = { type = "instant", target_effects = {
                { type = "script", effect_id = "awe-mimic-wake" },
            } } } },
        },
        dying_explosion = "awe-scrap-mimic-burst",
        dying_sound = sv(FS.mimic.death),
        graphics_set = {},
    }
    -- the same heap, still, for the decoys
    local c, s = SP.mimic_dormant.color, SP.mimic_dormant.shadow
    heap_pictures[i] = { layers = {
        { filename = G .. c.variants[i], width = c.width, height = c.height, shift = sh(c), scale = c.scale * cur },
        { filename = G .. s.variants[i], width = s.width, height = s.height, shift = sh(s), scale = s.scale * cur, draw_as_shadow = true },
    } }
    -- the fold back into a heap (played when an awake mimic settles)
    proto[#proto + 1] = explosion("awe-scrap-mimic-refold-" .. i, { variant_anim(fold, i, { frame_sequence = seq(n, 1), animation_speed = 0.4 }, true, 1) })
end
proto[#proto + 1] = {
    type = "simple-entity",
    name = "awe-scrap-heap",
    icon = G .. "v3-mimic-icon.png", icon_size = 64,
    flags = { "placeable-neutral", "placeable-off-grid", "not-deconstructable" },
    subgroup = "grass", order = "y-f-h",
    hidden_in_factoriopedia = true,
    max_health = 400,
    collision_box = { { -0.85, -0.7 }, { 0.85, 0.7 } },
    selection_box = { { -1.1, -1.0 }, { 1.1, 0.9 } },
    map_color = { r = 0.32, g = 0.26, b = 0.24 },
    count_as_rock_for_filtered_deconstruction = true,
    minable = { mining_time = 2, results = { { type = "item", name = "scrap", amount_min = 15, amount_max = 30 } } },
    mined_sound = { variations = {
        { filename = "__space-age__/sound/entity/recycler/recycler-jaw-move-1.ogg", volume = 0.6 },
        { filename = "__space-age__/sound/entity/recycler/recycler-jaw-move-2.ogg", volume = 0.6 },
    } },
    render_layer = "object",
    pictures = heap_pictures,
}

-- ── Scrap Skitter ──────────────────────────────────────────────────────────
cur = SIZE.skitter
local function skitter(name, calm)
    return {
        type = "unit",
        name = name,
        icon = G .. "v3-skitter-icon.png", icon_size = 64,
        flags = { "placeable-player", "placeable-enemy", "placeable-off-grid", "not-repairable", "breaths-air" },
        hidden_in_factoriopedia = calm or nil,
        subgroup = "enemies", order = calm and "y-f-b-c" or "y-f-b",
        max_health = 70,
        healing_per_tick = 0.01,
        resistances = { { type = "electric", percent = 30 } },
        collision_box = { { -0.2, -0.2 }, { 0.2, 0.2 } },
        selection_box = { { -0.5, -0.6 }, { 0.5, 0.4 } },
        impact_category = "metal",
        attack_parameters = {
            type = "projectile",
            range = 0.5,
            cooldown = calm and 30 or 26,      -- mad: x 0.88
            cooldown_deviation = 0.15,
            warmup = calm and 10 or 9,
            ammo_category = "melee",
            ammo_type = { target_type = "entity", action = { type = "direct", action_delivery = { type = "instant", target_effects = {
                { type = "damage", damage = { amount = 10, type = DMG } },
                { type = "create-explosion", entity_name = "awe-skitter-zap" },
            } } } },
            sound = sv(calm and FS.scrapskitter.attack or FS.scrapskitter.attack_mad),
            animation = calm and rotated(SP.skitter_attack, 0.4, "glow")
                or mad(rotated(SP.skitter_attack, 0.4 / 0.88, "glow"), SP.skitter_attack, 0.55, { 0, -0.15 }),
            range_mode = "bounding-box-to-bounding-box",
        },
        vision_distance = 30,
        movement_speed = calm and 0.1 or 0.238,   -- calm as before; mad: 8 % over the previous hunting 0.22
        distance_per_frame = calm and 0.05 or 0.044,
        absorptions_to_join_attack = {},
        distraction_cooldown = 300,
        min_pursue_time = 10 * 60,
        max_pursue_distance = 50,
        dying_explosion = "awe-skitter-pop",
        dying_sound = sv(FS.scrapskitter.death),
        warcry = sv(FS.scrapskitter.aggro),
        working_sound = FS.voice("scrapskitter", not calm, 6),
        corpse = "awe-scrap-skitter-corpse",
        run_animation = calm and rotated(SP.skitter_run, 1, "glowcalm", 0.3)
            or mad(rotated(SP.skitter_run, 1, "glow", 1.0), SP.skitter_run, 0.55, { 0, -0.15 }),
        ai_settings = AI,
    }
end
proto[#proto + 1] = skitter("awe-scrap-skitter", false)
proto[#proto + 1] = skitter("awe-scrap-skitter-calm", true)
proto[#proto + 1] = {
    type = "corpse",
    name = "awe-scrap-skitter-corpse",
    flags = { "placeable-neutral", "placeable-off-grid", "not-on-map" },
    hidden_in_factoriopedia = true,
    icon = G .. "v3-skitter-icon.png", icon_size = 64,
    selection_box = { { -0.4, -0.4 }, { 0.4, 0.4 } },
    selectable_in_game = false,
    subgroup = "corpses", order = "y-f-b",
    time_before_removed = 60 * 60,
    final_render_layer = "corpse",
    animation = rotated(SP.skitter_corpse, 1),
}

-- ── Arc Wraith ─────────────────────────────────────────────────────────────
cur = SIZE.wraith
local function tint_beam(b, damage)
    b.working_sound = nil
    if damage then
        b.action = { type = "direct", action_delivery = { type = "instant", target_effects = {
            { type = "damage", damage = { amount = damage, type = DMG } },
            { type = "create-sticker", sticker = "tesla-turret-slow" },
        } } }
    else
        b.action = nil
    end
    local function tint(t)
        if type(t) ~= "table" then return end
        if t.filename or t.filenames then t.tint = { 0.72, 0.5, 1.0 } end
        for _, v in pairs(t) do tint(v) end
    end
    tint(b.graphics_set)
    return b
end
local function beam_copy(from, name, damage)
    local b = table.deepcopy(data.raw.beam[from])
    b.name = name
    return tint_beam(b, damage)
end
-- Strike bolts: our own thick jagged bolt (v3-beam-bolt-*), long enough to
-- read on video; each hit lands a flash, sparks and a scorch on the target.
local function glow_anim(file, w, h, frames, scale, speed, extra)
    local a = { filename = G .. file, width = w, height = h, frame_count = frames, line_length = frames,
        scale = scale, animation_speed = speed, draw_as_glow = true, blend_mode = "additive" }
    for k, v in pairs(extra or {}) do a[k] = v end
    return a
end
local function bolt_set(scale)
    local body = glow_anim("v3-beam-bolt-body.png", 128, 64, 8, scale, 0.5)
    local tip = glow_anim("v3-beam-bolt-end.png", 64, 64, 8, scale * 1.2, 0.5)
    return { start = tip, ending = tip, head = body, tail = body, body = { body } }
end
local function strike_beam(name, damage, scale)
    local b = table.deepcopy(data.raw.beam["chain-tesla-turret-beam-bounce"])
    b.name = name
    b.working_sound = nil
    b.damage_interval = 100   -- one hit per bolt, however long it lingers
    b.action = { type = "direct", trigger_target_mask = { "common" }, action_delivery = { type = "instant", target_effects = {
        { type = "damage", damage = { amount = damage, type = DMG } },
        { type = "create-sticker", sticker = "tesla-turret-slow" },
        { type = "create-explosion", entity_name = "awe-wraith-impact" },
    } } }
    b.graphics_set.beam = bolt_set(scale)
    b.graphics_set.desired_segment_length = 128 * scale / 64
    b.graphics_set.randomize_animation_per_segment = true
    return b
end
proto[#proto + 1] = strike_beam("awe-wraith-beam-start", 16, 0.75)
proto[#proto + 1] = strike_beam("awe-wraith-beam-bounce", 10, 0.6)
proto[#proto + 1] = beam_copy("chain-tesla-turret-beam-bounce", "awe-arc-lick", nil)     -- scripted, visual only (calm)
-- The drain tether: motes of energy flow from the drained machine up into
-- the wraith's heart for as long as it feeds (scripted, near players only).
do
    local body = glow_anim("v3-beam-tether-body.png", 64, 32, 16, 0.6, 1)
    local tip = glow_anim("v3-beam-tether-end.png", 48, 48, 8, 0.7, 0.4)
    proto[#proto + 1] = {
        type = "beam", name = "awe-wraith-tether", flags = { "not-on-map" }, hidden = true,
        width = 0.5, damage_interval = 1000, action_triggered_automatically = false,
        target_offset = { 0, -2.15 },
        graphics_set = { beam = { start = tip, ending = tip, head = body, tail = body, body = { body } },
            desired_segment_length = 64 * 0.6 / 64 },
    }
end
proto[#proto + 1] = explosion("awe-wraith-impact", { { layers = {
        { filename = G .. "v3-fx-scorch.png", width = 96, height = 96, frame_count = 10, line_length = 10, scale = 0.8, animation_speed = 0.35 },
        glow_anim("v3-fx-impact.png", 96, 96, 10, 0.8, 0.35),
    } } }, { intensity = 0.9, size = 6, color = WB })
proto[#proto + 1] = explosion("awe-wraith-discharge", { glow_anim("v3-fx-discharge.png", 128, 128, 10, 0.75, 0.4, { shift = { 0, -2.15 } }) },
    { intensity = 1, size = 9, color = WB })
-- (No engine chain: a chain-active-trigger picks its jumps whatever the
-- trigger masks say, so it arced onto walls and characters. The script chains
-- the bolt pole to machine on each strike instead: scripts/creatures/fulgora.lua.)

local function wraith(name, calm)
    return {
        type = "unit",
        name = name,
        icon = G .. "v3-wraith-icon.png", icon_size = 64,
        flags = { "placeable-player", "placeable-enemy", "placeable-off-grid", "not-repairable" },
        hidden_in_factoriopedia = calm or nil,
        subgroup = "enemies", order = calm and "y-f-c-c" or "y-f-c",
        max_health = 500,
        healing_per_tick = 0.01,
        resistances = {
            { type = "electric", percent = 100 },
            { type = "laser", percent = 75 },
            { type = "fire", percent = 50 },
            { type = "poison", percent = 100 },
            { type = "acid", percent = 50 },
        },
        collision_box = { { -0.35, -0.35 }, { 0.35, 0.35 } },
        selection_box = { { -1.0, -3.2 }, { 1.0, -0.6 } },
        hit_visualization_box = { { -0.6, -2.7 }, { 0.6, -1.5 } },
        sticker_box = { { -0.6, -2.7 }, { 0.6, -1.5 } },
        render_layer = "air-object",
        impact_category = "organic",
        attack_parameters = {
            type = "beam",
            ammo_category = "beam",
            range = 7,
            cooldown = calm and 50 or 44,     -- mad: x 0.88
            warmup = calm and 24 or 21,       -- the strike lands on the frame the charged heart flares (frame 6 of 12)
            damage_modifier = 1,
            sound = sv(calm and FS.wraith.attack or FS.wraith.attack_mad),
            ammo_type = { target_type = "entity", action = { type = "direct", action_delivery = { type = "instant",
                source_effects = { { type = "create-explosion", entity_name = "awe-wraith-discharge" } },
                target_effects = {
                { type = "nested-result", action = { type = "direct", action_delivery = { type = "beam", beam = "awe-wraith-beam-start",
                    max_length = 9, duration = 40, add_to_shooter = false, destroy_with_source_or_target = false, source_offset = { 0, -2.15 } } } },
            } } } },
            animation = calm and rotated(SP.wraith_attack, 0.25, "glow")
                or mad(rotated(SP.wraith_attack, 0.25 / 0.88, "glow"), SP.wraith_attack, 1.0, { 0, -1.6 }),
        },
        vision_distance = 30,
        movement_speed = calm and 0.05 or 0.097,   -- calm as before; mad: 8 % over the previous hunting 0.09
        distance_per_frame = calm and 0.06 or 0.053,
        absorptions_to_join_attack = {},
        distraction_cooldown = 300,
        min_pursue_time = 10 * 60,
        max_pursue_distance = 50,
        dying_explosion = "awe-arc-wraith-death",
        dying_sound = sv(FS.wraith.death),
        warcry = sv(FS.wraith.aggro),
        -- mad: its own agitated loop once there is one, else the tesla hum
        working_sound = (calm or FS.loops.wraith) and FS.voice("wraith", not calm, 6) or
            { sound = { filename = "__space-age__/sound/entity/tesla-turret/tesla-turret-base.ogg", volume = 0.3 }, max_sounds_per_prototype = 2 },
        run_animation = calm and rotated(SP.wraith_run, 0.5, "glowcalm", 0.55, VIOLET)
            or mad(rotated(SP.wraith_run, 0.5 / 0.88, "glow", 1.0), SP.wraith_run, 1.0, { 0, -1.6 }),
        ai_settings = AI,
    }
end
proto[#proto + 1] = wraith("awe-arc-wraith", false)
proto[#proto + 1] = wraith("awe-arc-wraith-calm", true)

-- Script-played effect sounds (voices come from fauna_sounds).
proto[#proto + 1] = { type = "sound", name = "awe-wraith-born", filename = "__space-age__/sound/entity/lightning-attractor/lightning-attractor-discharge.ogg",
    volume = 0.9, category = "enemy", audible_distance_modifier = 2 }
proto[#proto + 1] = { type = "sound", name = "awe-wraith-drain", filename = "__base__/sound/accumulator-discharging.ogg", volume = 0.7, category = "enemy" }

data:extend(proto)

