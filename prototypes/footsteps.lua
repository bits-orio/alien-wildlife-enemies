-- Footsteps and wingbeats, synced to the run animation.
--
--   local FP = require("prototypes.footsteps")
--   FP.apply(unit_prototype, "cindermite")   -- sets walking_sound and running_sound_animation_positions
--   FP.cindermite.walking_sound, FP.cindermite.positions   -- or take the two fields yourself
--
-- The engine plays walking_sound on the run-animation frames listed in
-- running_sound_animation_positions (1-based frame numbers of the run sheet,
-- within 1..frame_count), as vanilla biters do. The positions were measured
-- from the Blender rigs' gaits (dev/blender/hd/<creature>/, the table is
-- reproduced by the sound project's sync_frames.py): a walker's frames are the
-- ones its feet land on, a flyer's the fastest downstroke of its wing. Calm
-- and mad twins, and the Hulk's tiers, share one run sheet, so they share the
-- positions. The Mire Stalker is a spider-unit with no run animation: its
-- legs fire FP.stalker_leg_effect when they hit the ground (prototypes/gleba.lua).
-- The Arc Wraith (a floating jelly) and the Magma Wyrm have no feet or wings: no sound.
-- Files: sound/<creature>/step-<n>.ogg or wing-<n>.ogg (the voices are the
-- <creature>_<kind>_<n>.ogg files next to them). Volumes were set against
-- the vanilla biter steps (sound-v3/steps/measure.py, ebur128).

local DIR = "__alien-wildlife-enemies__/sound/"

-- same aggregation as the vanilla biter steps: at most 3 at a time, the rest dropped
local AGG = { max_count = 3, remove = true, count_already_playing = true }

-- n variations; volume of variation i runs from vmin to vmax (as the vanilla steps: a different volume per take)
local function def(creature, kind, n, vmin, vmax, agg)
    local variations = {}
    for i = 1, n do
        local v = n == 1 and vmax or vmin + (vmax - vmin) * ((i * 3) % n) / math.max(1, n - 1)   -- spread, not sorted
        variations[i] = { filename = DIR .. creature .. "/" .. kind .. "-" .. i .. ".ogg", volume = math.floor(v * 1000 + 0.5) / 1000 }
    end
    return { variations = variations, aggregation = agg or AGG, priority = 192 }
end

local M = {
    -- walkers: positions = run frames on which a foot (or several) lands
    cindermite   = { positions = { 1, 4 },  walking_sound = def("cindermite",   "step", 8,  0.058, 0.087) },   -- 6 frames
    skitterer    = { positions = { 1, 7 },  walking_sound = def("skitterer",    "step", 8,  0.072, 0.107) },   -- 12 frames
    scrapskitter = { positions = { 1, 6 },  walking_sound = def("scrapskitter", "step", 8,  0.058, 0.087) },   -- 10 frames
    mimic        = { positions = { 1, 5 },  walking_sound = def("mimic",        "step", 8,  0.086, 0.13) },   -- 8 frames
    rimecrawler  = { positions = { 1, 5 },  walking_sound = def("rimecrawler",  "step", 8,  0.07, 0.104) },   -- 8 frames; 14 legs ripple, ~2 land on most frames
    glacierhulk  = { positions = { 1, 5 },  walking_sound = def("glacierhulk",  "step", 10, 0.124, 0.187) },   -- 8 frames
    -- flyers: positions = the wing's fastest downstroke frame
    emberwing    = { positions = { 3 },     walking_sound = def("emberwing",    "wing", 8,  0.062, 0.093) },   -- 8 frames
    bloatfly     = { positions = { 2 },     walking_sound = def("bloatfly",     "wing", 8,  0.038, 0.057) },   -- 5 frames
    shardharrier = { positions = { 4 },     walking_sound = def("shardharrier", "wing", 8,  0.046, 0.069) },   -- 12 frames
}

-- the Mire Stalker: one effect for every leg's leg_hit_the_ground_trigger
M.stalker = { walking_sound = def("stalker", "step", 8, 0.145, 0.217) }
M.stalker_leg_effect = { type = "play-sound", sound = M.stalker.walking_sound }

function M.apply(unit, creature)
    local c = assert(M[creature] and M[creature].positions, "no footsteps for " .. tostring(creature))
    unit.walking_sound = M[creature].walking_sound
    unit.running_sound_animation_positions = c
end

return M
