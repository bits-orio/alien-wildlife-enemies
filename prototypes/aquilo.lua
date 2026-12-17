-- the Aquilo fauna (design: the media folder's
-- aquilo/design.md). One family glow: cyan while calm, aurora violet while
-- hunting. Each creature has a calm and a hunting prototype over the same
-- sheets (glow tint, light, speed); the script swaps them at state changes.
--
--   Rime Crawler (wave)   awe-rime-crawler-calm / awe-rime-crawler
--       a frost isopod; its bite chills (awe-aquilo-chill sticker); it
--       shatters into glittering shards and leaves a heap of broken crystal.
--   Glacier Hulk (boss)   awe-glacier-hulk-calm-<tier> / awe-glacier-hulk-<tier>
--       a rock-and-ice golem; its attack is a ground-pound (warmup frames
--       raise the fists, the slam lands with the hit): a frost shockwave that
--       damages and chills everything in 5 tiles but walls, supports and rock;
--       dies into a heap of ice blocks (its corpse animation).
--   Shard Harrier (flyer) awe-shard-harrier-calm / awe-shard-harrier
--       a glass manta: no collision mask (it passes over walls, rock and
--       pillars), drawn in the air layer with its shadow on the floor; turrets
--       shoot it; its slash chills.
--
-- All damage is "awe-wildlife" (prototypes/damage.lua);
-- a host may make its walls immune. Voices: prototypes/sounds.lua
-- (rimecrawler, glacierhulk, shardharrier). Effects: aquilo_fx.lua. Sheets:
-- dev/blender/aquilo/ (build.py writes aquilo_sprites_*.lua).
if not mods["space-age"] then return end

local FX = require("prototypes.aquilo_fx")
local FS = require("prototypes.sounds")
local FP = require("prototypes.footsteps")   -- walking_sound + run-frame positions
local SC = require("prototypes.aquilo_sprites_crawler")   -- pre-HD crawler sheets (fallback)
local SCH = require("prototypes.hd.rimecrawler")          -- HD Rime Crawler (dev/blender/hd/rimecrawler)
local SH = require("prototypes.hd.glacierhulk")           -- HD Glacier Hulk (dev/blender/hd/glacierhulk)
local SR = require("prototypes.hd.shardharrier")          -- HD Shard Harrier (dev/blender/hd/shardharrier)
local G = "__alien-wildlife-enemies__/graphics/aquilo/"

local CALM, HUNT = { 0.25, 0.85, 1.0 }, { 0.55, 0.36, 1.0 }
-- Round 7, "they get faster when mad": the hunting twin attacks with a 12 %
-- shorter cooldown (and its attack animation and pound timing run as much
-- faster) and moves 8 % faster than it did before round 7 (the calm twin
-- keeps its slow, wary or lumbering pace), and shows it: its glow a notch
-- hotter (pinker violet) and brighter, the run-cycle pulse quicker, and every
-- attack bursts frost mist and violet glints off its crystals (FX.MAD_BURST).
local MAD = { cooldown = 0.88, speed = 1.08 }
local HUNT_HOT = { 0.72, 0.4, 1.0 }

local protos = {}
local function add(p) protos[#protos + 1] = p end

local function sheet(m, sub, extra)
    local t = { width = m.width, height = m.height, line_length = m.line_length, direction_count = m.direction_count,
        shift = m.shift, scale = m.scale, surface = "aquilo", usage = "enemy" }
    if m.frame_count and m.frame_count > 1 then t.frame_count = m.frame_count end
    if #m.filenames > 1 then
        t.filenames = {}
        for i, f in pairs(m.filenames) do t.filenames[i] = (m.dir or (G .. sub .. "/")) .. f end
        t.lines_per_file = m.lines_per_file
    else
        t.filename = (m.dir or (G .. sub .. "/")) .. m.filenames[1]
    end
    for k, v in pairs(extra or {}) do t[k] = v end
    return t
end

-- colour, glow (tinted per mood) and shadow layers of one animation
local function anim(S, sub, key, speed, glow, extra, body_tint)
    local e = { animation_speed = speed, tint = body_tint }
    for k, v in pairs(extra or {}) do e[k] = v end
    local layers = { sheet(S[key], sub, e) }
    if S[key .. "_glow"] and glow then
        local g = { animation_speed = speed, draw_as_glow = true, blend_mode = "additive", tint = glow }
        for k, v in pairs(extra or {}) do g[k] = v end
        layers[#layers + 1] = sheet(S[key .. "_glow"], sub, g)
    end
    if S[key .. "_shadow"] then
        layers[#layers + 1] = sheet(S[key .. "_shadow"], sub, { animation_speed = speed, draw_as_shadow = true })
    end
    return { layers = layers }
end

local function glow_tint(c, a) return { c[1] * a, c[2] * a, c[3] * a, a } end

local function with_aggregation(def, n)
    local d = table.deepcopy(def)
    d.aggregation = { max_count = n or 2, remove = true, count_already_playing = true }
    return d
end

local function hit(amount, extra_effects, source_effects)
    local effects = { { type = "damage", damage = { amount = amount, type = "awe-wildlife" } }, FX.CHILL }
    for _, e in pairs(extra_effects or {}) do effects[#effects + 1] = e end
    return { type = "direct", action_delivery = { type = "instant", target_effects = effects, source_effects = source_effects } }
end

local function corpse(name, S, sub, key, opts)
    local layers = { sheet(S[key], sub, { animation_speed = opts.speed or 1 }) }
    if S[key .. "_shadow"] then layers[#layers + 1] = sheet(S[key .. "_shadow"], sub, { animation_speed = opts.speed or 1, draw_as_shadow = true }) end
    add({
        type = "corpse", name = name, icon = opts.icon, hidden = true,
        flags = { "placeable-neutral", "placeable-off-grid", "not-on-map" },
        selection_box = opts.box, selectable_in_game = false,
        time_before_removed = opts.ttl, subgroup = "corpses", order = "c[corpse]-d[" .. name .. "]",
        final_render_layer = opts.layer or "lower-object-above-shadow",
        animation = { layers = layers },
        ground_patch = opts.patch and { filename = G .. "fx/rime.png", width = 256, height = 256, frame_count = 1,
            scale = opts.patch, tint = { 0.75, 0.88, 1.0, 0.85 } } or nil,
        ground_patch_fade_out_start = opts.patch and math.floor(opts.ttl * 0.6) or nil,
        ground_patch_fade_out_duration = opts.patch and math.floor(opts.ttl * 0.3) or nil,
    })
end

-- ── Rime Crawler ───────────────────────────────────────────────────────────
-- HD detail round: SCH builds the HD layers (calm and hunting glow sheets of
-- their own); the pre-HD sheets (SC) remain the fallback until removed.
local HDC = SCH.run ~= nil
local function crawler_anim(key, mood, speed, tint)
    if HDC then return SCH.anim(key, mood, speed, tint) end
    return anim(SC, "crawler", key, speed, tint)
end
if HDC or SC.run then
    local cbox = { icon = "__base__/graphics/icons/medium-biter.png", box = { { -0.65, -0.65 }, { 0.65, 0.65 } }, ttl = 60 * 25, patch = 0.29 }
    if HDC then add(SCH.corpse("awe-rime-crawler-corpse", cbox)) else corpse("awe-rime-crawler-corpse", SC, "crawler", "corpse", cbox) end
    for _, mood in pairs({ "calm", "hunt" }) do
        local hunting = mood == "hunt"
        add({
            type = "unit",
            name = hunting and "awe-rime-crawler" or "awe-rime-crawler-calm",
            icon = "__base__/graphics/icons/medium-biter.png",
            subgroup = "enemies", order = "aquilo-z-awe-crawler-" .. mood, hidden_in_factoriopedia = true,
            flags = { "placeable-player", "placeable-enemy", "placeable-off-grid", "not-repairable", "breaths-air" },
            max_health = 90, healing_per_tick = 0.01,
            resistances = { { type = "physical", decrease = 2, percent = 10 }, { type = "fire", percent = -40 },
                { type = "poison", percent = 50 }, { type = "awe-wildlife", percent = 100 } },
            -- HD review 2: the crawler is drawn 1.3x bigger (about a vanilla small biter)
            collision_box = { { -0.3, -0.3 }, { 0.3, 0.3 } },
            selection_box = { { -0.85, -1.05 }, { 0.85, 0.6 } },
            sticker_box = { { -0.5, -0.5 }, { 0.5, 0.5 } },
            collision_mask = { layers = { player = true, train = true, is_object = true }, not_colliding_with_itself = true },
            absorptions_to_join_attack = { pollution = 0 },
            ai_settings = { allow_try_return_to_spawner = false, destroy_when_commands_fail = false, join_attacks = false },
            radar_range = 0, vision_distance = 24,
            movement_speed = hunting and 0.2 * MAD.speed or 0.12,
            -- HD: the legs' stride (the hunting twin's legs cycle a touch quicker)
            distance_per_frame = HDC and SCH.distance_per_frame * (hunting and 0.92 or 1) or (hunting and 0.069 or 0.075),
            rotation_speed = 0.05,
            distraction_cooldown = 120, min_pursue_time = 600, max_pursue_distance = 40,
            impact_category = "glass",
            light = hunting and { intensity = 0.55, size = 4.8, color = HUNT_HOT, minimum_darkness = 0.15 }
                or { intensity = HDC and 0.4 or 0.3, size = HDC and 3.6 or 3, color = CALM, minimum_darkness = 0.15 },
            damaged_trigger_effect = { type = "create-entity", entity_name = "awe-aquilo-crawler-bite",
                offset_deviation = { { -0.2, -0.2 }, { 0.2, 0.2 } } },
            dying_explosion = "awe-aquilo-crawler-shatter",
            corpse = "awe-rime-crawler-corpse",
            dying_sound = with_aggregation(FS.rimecrawler.death, 3),
            working_sound = FS.voice("rimecrawler", hunting, 7),
            warcry = with_aggregation(FS.rimecrawler.aggro, 2),
            -- HD glow sheets carry the crystals' luminance (the old ones were flat masks): stronger tints
            walking_sound = FP.rimecrawler.walking_sound, running_sound_animation_positions = FP.rimecrawler.positions,
            run_animation = crawler_anim("run", mood, 1, glow_tint(hunting and HUNT_HOT or CALM, HDC and (hunting and 1 or 0.75) or (hunting and 0.9 or 0.45))),
            attack_parameters = {
                type = "projectile", ammo_category = "melee",
                cooldown = hunting and 35 * MAD.cooldown or 35, cooldown_deviation = 0.15, range = 0.8, range_mode = "bounding-box-to-bounding-box",
                ammo_type = { target_type = "entity", action = hit(12, { { type = "create-entity", entity_name = "awe-aquilo-crawler-bite" } },
                    hunting and FX.MAD_BURST(0.45, 2) or nil) },
                sound = with_aggregation(hunting and FS.rimecrawler.attack_mad or FS.rimecrawler.attack, 3),
                animation = crawler_anim("attack", mood, hunting and 0.4 / MAD.cooldown or 0.4, glow_tint(hunting and HUNT_HOT or HUNT, (hunting or HDC) and 1 or 0.8)),
            },
        })
    end
end

-- ── Glacier Hulk ───────────────────────────────────────────────────────────
if SH.run then
    corpse("awe-glacier-hulk-corpse", SH, "hulk", "death",
        { icon = "__base__/graphics/icons/behemoth-biter.png", box = { { -2, -2 }, { 2, 2 } }, ttl = 60 * 60, patch = 0.9, speed = 0.22 })
    local TIERS = { { 4000, 0.035 }, { 7500, 0.038 }, { 13000, 0.04 } }
    for tier, t in pairs(TIERS) do
        local hp, speed = t[1], t[2]
        for _, mood in pairs({ "calm", "hunt" }) do
            local hunting = mood == "hunt"
            local pace = hunting and MAD.cooldown or 1
            add({
                type = "unit",
                name = hunting and ("awe-glacier-hulk-" .. tier) or ("awe-glacier-hulk-calm-" .. tier),
                icon = "__base__/graphics/icons/behemoth-biter.png",
                subgroup = "enemies", order = "aquilo-z-awe-hulk-" .. tier .. "-" .. mood, hidden_in_factoriopedia = true,
                flags = { "placeable-player", "placeable-enemy", "placeable-off-grid", "not-repairable", "breaths-air" },
                max_health = hp, healing_per_tick = hp / 900 / 60,
                resistances = {
                    { type = "physical", decrease = 4, percent = 30 }, { type = "impact", percent = 80 },
                    { type = "explosion", decrease = 10, percent = 25 }, { type = "laser", percent = 20 },
                    { type = "fire", percent = -30 }, { type = "poison", percent = 90 }, { type = "acid", percent = 40 },
                    { type = "awe-wildlife", percent = 100 },
                },
                -- small for its size (like vanilla's big units): it must fit between
                -- the pillars of a real base, its fists reach over them
                collision_box = { { -0.6, -0.6 }, { 0.6, 0.6 } },
                selection_box = { { -2.2, -3.4 }, { 2.2, 1.4 } },
                sticker_box = { { -1.6, -2.4 }, { 1.6, 1.0 } },
                drawing_box_vertical_extension = 3,
                collision_mask = { layers = { player = true, train = true, is_object = true }, not_colliding_with_itself = true },
                absorptions_to_join_attack = { pollution = 0 },
                ai_settings = { allow_try_return_to_spawner = false, destroy_when_commands_fail = false, join_attacks = false, do_separation = false },
                radar_range = 0, vision_distance = 26,
                movement_speed = hunting and speed * 1.35 * MAD.speed or speed,
                distance_per_frame = hunting and 0.128 or 0.136,
                rotation_speed = 0.012,
                distraction_cooldown = 240, min_pursue_time = 8 * 60, max_pursue_distance = 30,
                is_military_target = true,
                has_belt_immunity = true,
                impact_category = "stone",
                light = hunting and { intensity = 0.9, size = 14, color = HUNT_HOT, minimum_darkness = 0.1 }
                    or { intensity = 0.55, size = 9, color = CALM, minimum_darkness = 0.1 },
                dying_explosion = "awe-aquilo-hulk-death",
                corpse = "awe-glacier-hulk-corpse",
                dying_sound = FS.glacierhulk.death,
                working_sound = FS.voice("glacierhulk", hunting, 6),
                warcry = FS.glacierhulk.aggro,
                walking_sound = FP.glacierhulk.walking_sound, running_sound_animation_positions = FP.glacierhulk.positions,
                run_animation = anim(SH, "hulk", "run", 1, glow_tint(hunting and HUNT_HOT or CALM, hunting and 1 or 0.7)),
                -- the ground-pound: warmup frames lift the fists, the slam lands with the hit
                -- (mad: the whole pound runs 1 / 0.88 times as fast)
                alternative_attacking_frame_sequence = {
                    warmup_frame_sequence = { 1, 2, 3, 4 }, warmup_animation_speed = 0.1 / pace,
                    warmup2_frame_sequence = { 4 },
                    attacking_frame_sequence = { 5, 6, 6 }, attacking_animation_speed = 0.12 / pace,
                    -- HD sheets keep all 8 pound frames: 7 recovers, 8 is back to stance
                    cooldown_frame_sequence = { 7, 8 }, cooldown_animation_speed = 0.05 / pace,
                    prepared_frame_sequence = { 4 }, prepared_animation_speed = 0.1 / pace,
                    back_to_walk_frame_sequence = { 8 }, back_to_walk_animation_speed = 0.2 / pace,
                },
                attack_parameters = {
                    type = "projectile", ammo_category = "melee",
                    cooldown = 150 * pace, cooldown_deviation = 0.1, warmup = math.floor(40 * pace + 0.5),
                    range = 3, min_attack_distance = 2, range_mode = "bounding-box-to-bounding-box",
                    ammo_type = { target_type = "entity", action = { type = "direct", action_delivery = { type = "instant",
                        target_effects = FX.POUND(({ 70, 110, 160 })[tier]), source_effects = hunting and FX.MAD_BURST(2.4, 5) or nil } } },
                    animation = anim(SH, "hulk", "attack", 0.12 / pace, glow_tint(hunting and HUNT_HOT or HUNT, 1)),
                },
                loot = { { type = "item", name = "ice", amount_min = 10 * tier, amount_max = 20 * tier } },
            })
        end
    end
end

-- ── Shard Harrier ──────────────────────────────────────────────────────────
if SR.run then
    corpse("awe-shard-harrier-corpse", SR, "harrier", "corpse",
        { icon = "__base__/graphics/icons/small-biter.png", box = { { -1.2, -1.0 }, { 1.2, 1.0 } }, ttl = 60 * 25, patch = 0.4 })
    for _, mood in pairs({ "calm", "hunt" }) do
        local hunting = mood == "hunt"
        add({
            type = "unit",
            name = hunting and "awe-shard-harrier" or "awe-shard-harrier-calm",
            icon = "__base__/graphics/icons/small-biter.png",
            subgroup = "enemies", order = "aquilo-z-awe-harrier-" .. mood, hidden_in_factoriopedia = true,
            flags = { "placeable-player", "placeable-enemy", "placeable-off-grid", "not-repairable", "breaths-air" },
            max_health = 220, healing_per_tick = 0.01,
            resistances = { { type = "physical", decrease = 3, percent = 15 }, { type = "fire", percent = -30 },
                { type = "poison", percent = 60 }, { type = "awe-wildlife", percent = 100 } },
            collision_box = { { -0.3, -0.3 }, { 0.3, 0.3 } },
            collision_mask = { layers = {} },
            -- HD review 2: dragon wings ~3.9 tiles across, body 1.2 tiles up on screen
            selection_box = { { -1.5, -2.1 }, { 1.5, -0.5 } },
            sticker_box = { { -0.7, -1.6 }, { 0.7, -0.8 } },
            drawing_box_vertical_extension = 3,
            render_layer = "air-object",
            has_belt_immunity = true,
            affected_by_tiles = false,
            absorptions_to_join_attack = { pollution = 0 },
            ai_settings = { allow_try_return_to_spawner = false, destroy_when_commands_fail = false, join_attacks = false },
            radar_range = 0, vision_distance = 26,
            movement_speed = hunting and 0.19 * MAD.speed or 0.11,
            distance_per_frame = hunting and 0.5 or 0.55,   -- HD: a 12-frame wingbeat
            rotation_speed = 0.035,
            distraction_cooldown = 120, min_pursue_time = 600, max_pursue_distance = 30,
            impact_category = "glass",
            light = hunting and { intensity = 0.55, size = 5.5, color = HUNT_HOT, minimum_darkness = 0.15, shift = { 0, -1.2 } }
                or { intensity = 0.3, size = 3.5, color = CALM, minimum_darkness = 0.15, shift = { 0, -1.2 } },
            dying_explosion = "awe-aquilo-harrier-shatter",
            corpse = "awe-shard-harrier-corpse",
            dying_sound = with_aggregation(FS.shardharrier.death, 2),
            working_sound = FS.voice("shardharrier", hunting, 7),
            warcry = with_aggregation(FS.shardharrier.aggro, 2),
            -- the hunting harrier's whole body shifts warm violet (its plates'
            -- opal fire turns magenta), the calm one stays cool: distinct at range
            walking_sound = FP.shardharrier.walking_sound, running_sound_animation_positions = FP.shardharrier.positions,
            run_animation = anim(SR, "harrier", "run", 1, glow_tint(hunting and HUNT_HOT or CALM, hunting and 1 or 0.75), nil,
                hunting and { 1.0, 0.68, 1.0 } or { 0.72, 0.95, 1.0 }),
            attack_parameters = {
                type = "projectile", ammo_category = "melee",
                cooldown = hunting and 50 * MAD.cooldown or 50, cooldown_deviation = 0.2, range = 1.2, range_mode = "bounding-box-to-bounding-box",
                ammo_type = { target_type = "entity", action = hit(18, { { type = "create-entity", entity_name = "awe-aquilo-harrier-slash" } },
                    hunting and FX.MAD_BURST(1.6, 3) or nil) },
                sound = with_aggregation(hunting and FS.shardharrier.attack_mad or FS.shardharrier.attack, 2),
                animation = anim(SR, "harrier", "attack", hunting and 0.3 / MAD.cooldown or 0.3, glow_tint(hunting and HUNT_HOT or HUNT, 1), nil, { 1.0, 0.68, 1.0 }),
            },
        })
    end
end

data:extend(protos)
