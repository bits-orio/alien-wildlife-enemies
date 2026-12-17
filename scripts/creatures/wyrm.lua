-- The Magma Wyrm, Vulcanus's boss. A scripted crossing (scripts/crosser.lua):
-- after a warning it breaks out of the land (a rock face where the host has
-- them, the ground itself in open country), crosses wrecking belts,
-- machines, turrets, poles and characters in its swath, and sinks back in on
-- the far side. Its bites deal "awe-wildlife" damage (hosts may make their
-- walls immune). Turrets and players shoot it through invisible hitboxes
-- that share one health pool. Killed, it bursts head to tail and leaves a
-- demolisher carcass and ore.
--
-- Look (design sheet in the media folder wyrm/v3/design.md): a split-
-- backed basalt wyrm; the molten fissure down its spine breathes dull red
-- while it crosses calm and burns lava red when it hunts (a target
-- close ahead or hurt): glow tint, ember plumes with a pulsing light layer,
-- a heat bloom on the floor where it is about to bite, snapping mandibles.
--
--   wyrm.summon(surface, position, intensity, opts) -> bool
--   (filming scenes: scripts/scenes/demo_wyrm.lua)
local crosser = require("scripts.crosser")
local host = require("scripts.host")

local HITBOX = "awe-wyrm-hitbox"
local function in_home_region(surface, x, y)         -- Vulcanus only
    return host.is_region(surface, x, y, "vulcanus")
end

local wyrm = {}
local SHEETS = require("prototypes.hd.wyrm") -- direction counts of the art (HD sheets)
local function dirs_of(part) return SHEETS[part].dirs, SHEETS[part].shadow_dirs end

local MAX_PER_SURFACE = 2

-- Segments taper toward the tail like the vanilla demolisher: one rendered
-- size per type, drawn at a per-segment scale.
local function taper(k, n)
    local t = (k - 1) / math.max(1, n - 1)
    return 1.0 - 0.28 * t * t
end

local function seg_type(base, gap, light)
    return {
        anim = "awe-wyrm-" .. base, glow = "awe-wyrm-" .. base .. "-glow", shadow = "awe-wyrm-" .. base .. "-shadow",
        dirs = dirs_of(base), shadow_dirs = select(2, dirs_of(base)), gap = gap, light = light,
        plume = { calm = "awe-wyrm-plume-calm", hunt = "awe-wyrm-plume-hunt", height = 0.9 },
    }
end

local HEAD_POSES = { "awe-wyrm-head-0", "awe-wyrm-head-1" }
local HEAD_GLOW = { "awe-wyrm-head-0-glow", "awe-wyrm-head-1-glow" }

local SPEC = {
    -- hunting ("mad") speed; calm cruises at calm_speed of it. Round 7: the
    -- surge is 8% quicker than before, the calm cruise unchanged (0.55 x 1/1.08)
    speed = function(i) return 1.08 * (0.1 + 0.015 * i) end, calm_speed = 0.51,
    segments = function(i)
        local n = 4 + 2 * i
        local list = { "head" }
        for k = 1, n do
            local ty = (k % 3 == 2) and "body-b" or "body-a"
            -- the head model sits 0.6 tiles behind its path point (wyrm.py HEAD_SHIFT)
            list[#list + 1] = { ty, k == 1 and 2.5 or 1.62 * taper(k, n + 1), taper(k, n + 1) }
        end
        list[#list + 1] = { "tail", 1.45 * taper(n + 1, n + 1), taper(n + 1, n + 1) }
        return list
    end,
    types = {
        head = {
            anim = HEAD_POSES, glow = HEAD_GLOW, shadow = "awe-wyrm-head-shadow", dirs = dirs_of("head"), shadow_dirs = select(2, dirs_of("head")), gap = 0, light = true, scale = 1.2,
            pose_seq = { calm = { 0, 0, 0, 0, 0, 1, 1, 0, 0, 0 }, hunt = { 0, 1, 1, 0, 0, 1 } }, pose_ticks = 6,
        },
        ["body-a"] = seg_type("body-a", 1.62),
        ["body-b"] = seg_type("body-b", 1.62, true),
        tail = seg_type("tail", 1.45),
    },
    hitbox = HITBOX,
    health = function(i) return ({ 1500, 4000, 9000 })[i] end,
    -- bites happen only while hunting; round 7: intervals x 0.88 (were 15 / 8)
    bite = "awe-wyrm-bite", crush = "awe-wyrm-crush", bite_every = 13, crush_every = 7, reach = 1.5,
    -- calm: dim amber-orange veins; hunting: deep lava red with a bright core
    -- the art's seams are neutral (round 7b): these tints alone give the hue
    -- HD round: hunting pushed to a deeper, more saturated lava red (the user)
    glow_tint = { calm = { 0.85, 0.4, 0.09, 1 }, hunt = { 1, 0.1, 0.025, 1 } },
    light = { calm = { 3, 0.35, { 1, 0.5, 0.15 } }, hunt = { 5.5, 1, { 1, 0.1, 0.03 } }, color = { 1, 0.45, 0.12 } },
    -- HD round: the body swims through the ground in height (scripts/crosser.lua
    -- spec.arch): up from under a rubble rim at each hole, a hump, then a swim wave
    arch = { rise = 3.2, sink = 0.55, hump = 0.8, cruise = 0.3, swim = 0.22, wave = 13,
        lip_front = "awe-wyrm-lip-front", lip_back = "awe-wyrm-lip-back" },
    death_tint = { 1, 1, 1, 1 }, husk_tint = { 0.42, 0.39, 0.37, 1 }, husk_ttl = 900,
    drip = "awe-wyrm-drip", drip_every = 30,
    bloom = "awe-wyrm-bloom",
    burst = "awe-wyrm-burst",
    emerge = "awe-wyrm-emerge", emerge_small = "awe-wyrm-emerge-small", emerge_warn = "awe-wyrm-erupt",
    warn_ticks = 240, warn_anim = "awe-wyrm-cracks", warn_frames = 16, warn_glow = "awe-wyrm-fissure",
    warn_text = "The basalt is cracking...",
    sounds = {
        rumble = "awe-wyrm-rumble", move = "awe-wyrm-move",
        idle = "awe-wyrm-idle", aggro = "awe-wyrm-aggro", death = "awe-wyrm-death",
        agitated = "awe-wyrm-agitated", tell = "awe-wyrm-tell",
    },
    render_layer = "object", open_layer = "higher-object-under", shadow_layer = "lower-object",
    plume_layer = "higher-object-above",
    min_span = 8, max_span = 46,
    wiggle = { amp = 0.9, wave = 16 }, bow = 2.5,
}

-- Killed: a demolisher carcass where there is room (mine it for tungsten,
-- it also counts for the vanilla research trigger) plus spilled ore.
function SPEC.on_death(c, surface, pos)
    local corpse = c.intensity >= 3 and "medium-demolisher-corpse" or "small-demolisher-corpse"
    if prototypes.entity[corpse] then
        local spot = surface.find_non_colliding_position(corpse, pos, 6, 0.5)
        local open = spot ~= nil
        for _, o in pairs({ { -2, -2 }, { 2, -2 }, { -2, 2 }, { 2, 2 }, { 0, 0 } }) do
            if open and not crosser.is_open(surface, spot.x + o[1], spot.y + o[2]) then open = false end
        end
        if open then surface.create_entity { name = corpse, position = spot, force = "neutral" } end
    end
    for _, s in pairs({ { "tungsten-ore", 40 * c.intensity }, { "calcite", 20 * c.intensity } }) do
        if prototypes.item[s[1]] then
            surface.spill_item_stack { position = pos, stack = { name = s[1], count = s[2] }, enable_looted = true, allow_belts = false }
        end
    end
    storage.wyrm_outcome = storage.wyrm_outcome or {}
    storage.wyrm_outcome[c.id] = "killed"
end

function SPEC.on_finish(c)
    log("AWE wyrm #" .. c.id .. " went back into the land, hp " .. math.floor(c.hp) .. "/" .. c.max_hp)
    storage.wyrm_outcome = storage.wyrm_outcome or {}
    storage.wyrm_outcome[c.id] = "left"
end

local function ready()
    return prototypes.entity[HITBOX] ~= nil -- defined together with the art and sounds
end

function wyrm.summon(surface, position, intensity, opts)
    if not (ready() and surface and surface.valid) then return false end
    if not in_home_region(surface, position.x, position.y) then return false end
    if crosser.count("wyrm", surface.index) >= MAX_PER_SURFACE then return false end
    return crosser.start("wyrm", surface, position, intensity or 1, opts) ~= nil
end

function wyrm.register(bus)
    crosser.define(bus, "wyrm", SPEC)
    -- Vulcanus: the wyrm is the boss; the Cinder Mite (scripts/creatures/cinder.lua)
    -- comes in waves, the Emberwing flies.
    local cinder = require("scripts.creatures.cinder")
    require("scripts.registry").register("vulcanus", {
        boss = function(surface, pos, tier) return wyrm.summon(surface, pos, tier) end,
        wave = cinder.wave,
        flyer = cinder.flyer,
    })
end

wyrm.HITBOX = wyrm.HITBOX or HITBOX

return wyrm
