-- The voice of every creature, one table per creature with four kinds of
-- sound. Creature prototypes and scripts only read it.
--
--   local FS = require("prototypes.sounds")
--   FS.wyrm.attack   -- a SoundDefinition ({variations = {...}}), for unit
--                    -- prototypes (attack_parameters.sound, dying_sound, ...)
--   "awe-wyrm-attack"  -- the same as a sound prototype, for
--                    -- player.play_sound / surface.play_sound in scripts
--
-- Kinds: idle (passive, now and then while out; already the quieter, lower
-- calm shade), aggro (once, when it turns mad), attack (every bite, stomp,
-- zap), death, plus agitated (the mad loop), tell (a boss's warning) and
-- attack_mad (attacks a touch higher). Calm and mad twins take their
-- working_sound from FS.voice(creature, mad, every_s).
-- Creatures: wyrm, stalker, skitterer, mimic, scrapskitter, wraith,
-- cindermite, rimecrawler, glacierhulk, emberwing, bloatfly, shardharrier.
--
-- Generated with MOSS-SoundEffect v2.0 (OpenMOSS / MOSS AI, Apache-2.0; see
-- CREDITS.md): each voice is a real animal call (lion, hawk, frog, rat ...)
-- varispeeded for size, with at most two quiet foley layers, a sub layer for
-- the bosses and a baked-in outdoor reverb (idle most, hits least). Volumes
-- below put every file at the in-game loudness of the vanilla biter sound of
-- its size class (swarm = small biter, flyer = medium, boss = behemoth).
-- A kind with no file falls back to a vanilla sound;
-- FS.placeholder[creature][kind] is true for those.

local CREATURES = { "wyrm", "stalker", "skitterer", "mimic", "scrapskitter", "wraith",
    "cindermite", "rimecrawler", "glacierhulk", "emberwing", "bloatfly", "shardharrier" }
local KINDS = { "idle", "aggro", "attack", "death" }

local function vanilla(name, n, volume)
    local v = {}
    for i = 1, n do
        v[#v + 1] = { filename = "__base__/sound/creatures/" .. name .. "-" .. i .. ".ogg", volume = volume or 0.6 }
    end
    return { variations = v }
end

local PLACEHOLDER = {
    idle = vanilla("biter-call", 6, 0.5),
    aggro = vanilla("biter-roar-big", 5, 0.6),
    attack = vanilla("biter-roar-mid", 7, 0.6),
    death = vanilla("biter-death-big", 5, 0.7),
}

-- Generated sounds: FILES[creature][kind] = { {file, volume}, ... } with the
-- files under __alien-wildlife-enemies__/sound/<creature>/.
local FILES = {
    wyrm = {
        idle = { { "wyrm_idle_1.ogg", 0.52 }, { "wyrm_idle_2.ogg", 0.51 }, { "wyrm_idle_3.ogg", 0.52 }, { "wyrm_idle_4.ogg", 0.51 } },
        aggro = { { "wyrm_aggro_1.ogg", 0.52 }, { "wyrm_aggro_2.ogg", 0.52 }, { "wyrm_aggro_3.ogg", 0.52 } },
        attack = { { "wyrm_attack_1.ogg", 0.52 }, { "wyrm_attack_2.ogg", 0.54 }, { "wyrm_attack_3.ogg", 0.52 }, { "wyrm_attack_4.ogg", 0.52 } },
        death = { { "wyrm_death_1.ogg", 1 }, { "wyrm_death_2.ogg", 1 }, { "wyrm_death_3.ogg", 1 } },
        agitated = { { "wyrm_agitated_1.ogg", 0.41 }, { "wyrm_agitated_2.ogg", 0.41 }, { "wyrm_agitated_3.ogg", 0.41 } },
        tell = { { "wyrm_tell_1.ogg", 0.52 }, { "wyrm_tell_2.ogg", 0.52 }, { "wyrm_tell_3.ogg", 0.52 } },
    },
    stalker = {
        idle = { { "stalker_idle_1.ogg", 0.51 }, { "stalker_idle_2.ogg", 0.52 }, { "stalker_idle_3.ogg", 0.52 }, { "stalker_idle_4.ogg", 0.52 } },
        aggro = { { "stalker_aggro_1.ogg", 0.52 }, { "stalker_aggro_2.ogg", 0.52 }, { "stalker_aggro_3.ogg", 0.52 } },
        attack = { { "stalker_attack_1.ogg", 0.52 }, { "stalker_attack_2.ogg", 0.52 }, { "stalker_attack_3.ogg", 0.53 }, { "stalker_attack_4.ogg", 0.53 } },
        death = { { "stalker_death_1.ogg", 1 }, { "stalker_death_2.ogg", 1 }, { "stalker_death_3.ogg", 1 } },
        agitated = { { "stalker_agitated_1.ogg", 0.43 }, { "stalker_agitated_2.ogg", 0.41 }, { "stalker_agitated_3.ogg", 0.41 } },
        tell = { { "stalker_tell_1.ogg", 0.52 }, { "stalker_tell_2.ogg", 0.52 }, { "stalker_tell_3.ogg", 0.52 } },
    },
    skitterer = {
        idle = { { "skitterer_idle_1.ogg", 0.4 }, { "skitterer_idle_2.ogg", 0.4 }, { "skitterer_idle_3.ogg", 0.4 }, { "skitterer_idle_4.ogg", 0.4 } },
        aggro = { { "skitterer_aggro_1.ogg", 0.33 }, { "skitterer_aggro_2.ogg", 0.33 }, { "skitterer_aggro_3.ogg", 0.33 } },
        attack = { { "skitterer_attack_1.ogg", 0.32 }, { "skitterer_attack_2.ogg", 0.36 }, { "skitterer_attack_3.ogg", 0.32 }, { "skitterer_attack_4.ogg", 0.32 } },
        death = { { "skitterer_death_1.ogg", 0.49 }, { "skitterer_death_2.ogg", 0.48 }, { "skitterer_death_3.ogg", 0.48 } },
        agitated = { { "skitterer_agitated_1.ogg", 0.26 }, { "skitterer_agitated_2.ogg", 0.26 }, { "skitterer_agitated_3.ogg", 0.26 } },
    },
    mimic = {
        idle = { { "mimic_idle_1.ogg", 0.51 }, { "mimic_idle_2.ogg", 0.52 }, { "mimic_idle_3.ogg", 0.51 }, { "mimic_idle_4.ogg", 0.51 } },
        aggro = { { "mimic_aggro_1.ogg", 0.53 }, { "mimic_aggro_2.ogg", 0.53 }, { "mimic_aggro_3.ogg", 0.51 } },
        attack = { { "mimic_attack_1.ogg", 0.53 }, { "mimic_attack_2.ogg", 0.53 }, { "mimic_attack_3.ogg", 0.52 } },
        death = { { "mimic_death_1.ogg", 1 }, { "mimic_death_2.ogg", 1 }, { "mimic_death_3.ogg", 1 } },
        agitated = { { "mimic_agitated_1.ogg", 0.41 }, { "mimic_agitated_2.ogg", 0.42 }, { "mimic_agitated_3.ogg", 0.42 } },
        tell = { { "mimic_tell_1.ogg", 0.52 }, { "mimic_tell_2.ogg", 0.51 }, { "mimic_tell_3.ogg", 0.52 } },
    },
    scrapskitter = {
        idle = { { "scrapskitter_idle_1.ogg", 0.4 }, { "scrapskitter_idle_2.ogg", 0.4 }, { "scrapskitter_idle_3.ogg", 0.4 }, { "scrapskitter_idle_4.ogg", 0.4 } },
        aggro = { { "scrapskitter_aggro_1.ogg", 0.33 }, { "scrapskitter_aggro_2.ogg", 0.33 }, { "scrapskitter_aggro_3.ogg", 0.33 } },
        attack = { { "scrapskitter_attack_1.ogg", 0.33 }, { "scrapskitter_attack_2.ogg", 0.34 }, { "scrapskitter_attack_3.ogg", 0.35 }, { "scrapskitter_attack_4.ogg", 0.35 } },
        death = { { "scrapskitter_death_1.ogg", 0.48 }, { "scrapskitter_death_2.ogg", 0.48 }, { "scrapskitter_death_3.ogg", 0.49 } },
        agitated = { { "scrapskitter_agitated_1.ogg", 0.26 }, { "scrapskitter_agitated_2.ogg", 0.27 }, { "scrapskitter_agitated_3.ogg", 0.26 } },
    },
    wraith = {
        idle = { { "wraith_idle_1.ogg", 0.47 }, { "wraith_idle_2.ogg", 0.47 }, { "wraith_idle_3.ogg", 0.46 }, { "wraith_idle_4.ogg", 0.47 } },
        aggro = { { "wraith_aggro_1.ogg", 0.32 }, { "wraith_aggro_2.ogg", 0.32 }, { "wraith_aggro_3.ogg", 0.33 } },
        attack = { { "wraith_attack_1.ogg", 0.32 }, { "wraith_attack_2.ogg", 0.33 }, { "wraith_attack_3.ogg", 0.34 }, { "wraith_attack_4.ogg", 0.34 } },
        death = { { "wraith_death_1.ogg", 0.57 }, { "wraith_death_2.ogg", 0.58 }, { "wraith_death_3.ogg", 0.58 } },
        agitated = { { "wraith_agitated_1.ogg", 0.26 }, { "wraith_agitated_2.ogg", 0.26 }, { "wraith_agitated_3.ogg", 0.27 } },
    },
    cindermite = {
        idle = { { "cindermite_idle_1.ogg", 0.4 }, { "cindermite_idle_2.ogg", 0.4 }, { "cindermite_idle_3.ogg", 0.4 }, { "cindermite_idle_4.ogg", 0.4 } },
        aggro = { { "cindermite_aggro_1.ogg", 0.37 }, { "cindermite_aggro_2.ogg", 0.34 }, { "cindermite_aggro_3.ogg", 0.34 } },
        attack = { { "cindermite_attack_1.ogg", 0.33 }, { "cindermite_attack_2.ogg", 0.33 }, { "cindermite_attack_3.ogg", 0.34 }, { "cindermite_attack_4.ogg", 0.34 } },
        death = { { "cindermite_death_1.ogg", 0.5 }, { "cindermite_death_2.ogg", 0.57 }, { "cindermite_death_3.ogg", 0.49 } },
        agitated = { { "cindermite_agitated_1.ogg", 0.27 }, { "cindermite_agitated_2.ogg", 0.27 }, { "cindermite_agitated_3.ogg", 0.26 } },
    },
    rimecrawler = {
        idle = { { "rimecrawler_idle_1.ogg", 0.41 }, { "rimecrawler_idle_2.ogg", 0.42 }, { "rimecrawler_idle_3.ogg", 0.41 }, { "rimecrawler_idle_4.ogg", 0.41 } },
        aggro = { { "rimecrawler_aggro_1.ogg", 0.34 }, { "rimecrawler_aggro_2.ogg", 0.32 }, { "rimecrawler_aggro_3.ogg", 0.37 } },
        attack = { { "rimecrawler_attack_1.ogg", 0.34 }, { "rimecrawler_attack_2.ogg", 0.34 }, { "rimecrawler_attack_3.ogg", 0.34 }, { "rimecrawler_attack_4.ogg", 0.34 } },
        death = { { "rimecrawler_death_1.ogg", 0.48 }, { "rimecrawler_death_2.ogg", 0.48 }, { "rimecrawler_death_3.ogg", 0.48 } },
        agitated = { { "rimecrawler_agitated_1.ogg", 0.26 }, { "rimecrawler_agitated_2.ogg", 0.26 }, { "rimecrawler_agitated_3.ogg", 0.27 } },
    },
    glacierhulk = {
        idle = { { "glacierhulk_idle_1.ogg", 0.52 }, { "glacierhulk_idle_2.ogg", 0.52 }, { "glacierhulk_idle_3.ogg", 0.52 }, { "glacierhulk_idle_4.ogg", 0.52 } },
        aggro = { { "glacierhulk_aggro_1.ogg", 0.52 }, { "glacierhulk_aggro_2.ogg", 0.52 }, { "glacierhulk_aggro_3.ogg", 0.53 } },
        attack = { { "glacierhulk_attack_1.ogg", 0.52 }, { "glacierhulk_attack_2.ogg", 0.51 }, { "glacierhulk_attack_3.ogg", 0.51 }, { "glacierhulk_attack_4.ogg", 0.52 } },
        death = { { "glacierhulk_death_1.ogg", 1 }, { "glacierhulk_death_2.ogg", 1 }, { "glacierhulk_death_3.ogg", 1 } },
        agitated = { { "glacierhulk_agitated_1.ogg", 0.41 }, { "glacierhulk_agitated_2.ogg", 0.41 }, { "glacierhulk_agitated_3.ogg", 0.41 } },
        tell = { { "glacierhulk_tell_1.ogg", 0.52 }, { "glacierhulk_tell_2.ogg", 0.52 }, { "glacierhulk_tell_3.ogg", 0.52 } },
    },
    emberwing = {
        idle = { { "emberwing_idle_1.ogg", 0.48 }, { "emberwing_idle_2.ogg", 0.48 }, { "emberwing_idle_3.ogg", 0.47 }, { "emberwing_idle_4.ogg", 0.48 } },
        aggro = { { "emberwing_aggro_1.ogg", 0.32 }, { "emberwing_aggro_2.ogg", 0.32 }, { "emberwing_aggro_3.ogg", 0.33 } },
        attack = { { "emberwing_attack_1.ogg", 0.33 }, { "emberwing_attack_2.ogg", 0.32 }, { "emberwing_attack_3.ogg", 0.33 }, { "emberwing_attack_4.ogg", 0.32 } },
        death = { { "emberwing_death_1.ogg", 0.57 }, { "emberwing_death_2.ogg", 0.58 }, { "emberwing_death_3.ogg", 0.57 } },
        agitated = { { "emberwing_agitated_1.ogg", 0.26 }, { "emberwing_agitated_2.ogg", 0.27 }, { "emberwing_agitated_3.ogg", 0.26 } },
    },
    bloatfly = {
        idle = { { "bloatfly_idle_1.ogg", 0.46 }, { "bloatfly_idle_2.ogg", 0.46 }, { "bloatfly_idle_3.ogg", 0.47 }, { "bloatfly_idle_4.ogg", 0.47 } },
        aggro = { { "bloatfly_aggro_1.ogg", 0.32 }, { "bloatfly_aggro_2.ogg", 0.32 }, { "bloatfly_aggro_3.ogg", 0.32 } },
        attack = { { "bloatfly_attack_1.ogg", 0.33 }, { "bloatfly_attack_2.ogg", 0.33 }, { "bloatfly_attack_3.ogg", 0.33 }, { "bloatfly_attack_4.ogg", 0.33 } },
        death = { { "bloatfly_death_1.ogg", 0.58 }, { "bloatfly_death_2.ogg", 0.57 }, { "bloatfly_death_3.ogg", 0.58 } },
        agitated = { { "bloatfly_agitated_1.ogg", 0.26 }, { "bloatfly_agitated_2.ogg", 0.26 }, { "bloatfly_agitated_3.ogg", 0.25 } },
    },
    shardharrier = {
        idle = { { "shardharrier_idle_1.ogg", 0.48 }, { "shardharrier_idle_2.ogg", 0.48 }, { "shardharrier_idle_3.ogg", 0.48 }, { "shardharrier_idle_4.ogg", 0.48 } },
        aggro = { { "shardharrier_aggro_1.ogg", 0.33 }, { "shardharrier_aggro_2.ogg", 0.32 }, { "shardharrier_aggro_3.ogg", 0.33 } },
        attack = { { "shardharrier_attack_1.ogg", 0.33 }, { "shardharrier_attack_2.ogg", 0.33 }, { "shardharrier_attack_3.ogg", 0.33 }, { "shardharrier_attack_4.ogg", 0.32 } },
        death = { { "shardharrier_death_1.ogg", 0.58 }, { "shardharrier_death_2.ogg", 0.55 }, { "shardharrier_death_3.ogg", 0.58 } },
        agitated = { { "shardharrier_agitated_1.ogg", 0.26 }, { "shardharrier_agitated_2.ogg", 0.26 }, { "shardharrier_agitated_3.ogg", 0.26 } },
    },
}

-- The sound shows the mood: extra generated files per creature.
--   agitated: a short seamless loop (growl, chitter, crackle) that a mad
--             creature carries; the mad twin's working_sound loops it
--   tell:     bosses only (wyrm, stalker, mimic, glacierhulk): the warning
--             call heard as the boss breaks out, before it is seen
-- Without a file, both are derived from the creature's own idle and aggro files.
local function file_list(c, k)
    local list = FILES[c] and FILES[c][k]
    if not (list and #list > 0) then return nil end
    local v = {}
    for _, f in pairs(list) do
        v[#v + 1] = { filename = "__alien-wildlife-enemies__/sound/" .. c .. "/" .. f[1], volume = f[2] or 0.7 }
    end
    return { variations = v }
end

-- A copy of a SoundDefinition with every variation's volume scaled (capped
-- at 1) and its playback speed set (speed also shifts the pitch).
local function shaded(def, volume, speed)
    local out = table.deepcopy(def)
    for _, v in pairs(out.variations) do
        v.volume = math.min(1, (v.volume or 0.7) * volume)
        v.speed = speed
    end
    return out
end

-- How calm and mad sound, relative to the generated files:
--   calm idle: 15 % quieter and 6 % lower, so a calm creature is a
--              presence you notice now and then
--   mad:       the agitated loop (or, without one, the idle 12 % higher and
--              full volume, three times as often); attacks 6 % higher
local MOOD = {
    calm_volume = 0.85, calm_speed = 0.94,
    mad_volume = 1, mad_speed = 1.12,
    attack_speed = 1.06,
    tell_volume = 1, tell_speed = 0.85,
}

local FS = { placeholder = {}, loops = {}, mood = MOOD }
for _, c in pairs(CREATURES) do
    FS[c] = {}
    FS.placeholder[c] = {}
    for _, k in pairs(KINDS) do
        local def = file_list(c, k)
        if def then
            FS[c][k] = def
        else
            FS[c][k] = table.deepcopy(PLACEHOLDER[k])
            FS.placeholder[c][k] = true
        end
    end
    -- the calm idle replaces the plain one everywhere (units and scripts)
    FS[c].idle = shaded(FS[c].idle, MOOD.calm_volume, MOOD.calm_speed)
    FS[c].attack_mad = shaded(FS[c].attack, 1, MOOD.attack_speed)
    local loop = file_list(c, "agitated")
    FS.loops[c] = loop ~= nil
    FS[c].agitated = loop or shaded(FS[c].idle, MOOD.mad_volume / MOOD.calm_volume, MOOD.mad_speed)
    FS[c].tell = file_list(c, "tell") or shaded(FS[c].aggro, MOOD.tell_volume, MOOD.tell_speed)
end

-- The working_sound of a calm or mad twin.
--   FS.voice("cindermite", false, 7)  -- calm: the quiet idle, about every 7 s
--   FS.voice("cindermite", true)      -- mad: the agitated loop, or without
--                                     -- one the agitated call every ~2.5 s
function FS.voice(c, mad, every_s)
    if not mad then
        return { sound = FS[c].idle, probability = 1 / (60 * (every_s or 7)), max_sounds_per_prototype = 2 }
    end
    if FS.loops[c] then
        return { sound = FS[c].agitated, max_sounds_per_prototype = 2 }
    end
    return { sound = FS[c].agitated, probability = 1 / (60 * 2.5), max_sounds_per_prototype = 3 }
end

-- Sound prototypes, once per load (this file is required by several others):
-- awe-<creature>-<kind> for idle (calm), aggro, attack, death,
-- agitated, tell and attack-mad.
if not (data.raw.sound and data.raw.sound["awe-wyrm-idle"]) then
    local all = { "idle", "aggro", "attack", "death", "agitated", "tell" }
    for _, c in pairs(CREATURES) do
        local big = c == "wyrm" or c == "stalker" or c == "glacierhulk" or c == "mimic"
        for _, k in pairs(all) do
            data:extend({ {
                type = "sound",
                name = "awe-" .. c .. "-" .. k,
                category = "enemy",
                variations = FS[c][k].variations,
                audible_distance_modifier = k == "tell" and 3 or (big and 2 or 1),
            } })
        end
        data:extend({ {
            type = "sound", name = "awe-" .. c .. "-attack-mad", category = "enemy",
            variations = FS[c].attack_mad.variations, audible_distance_modifier = big and 2 or 1,
        } })
    end
end

return FS
