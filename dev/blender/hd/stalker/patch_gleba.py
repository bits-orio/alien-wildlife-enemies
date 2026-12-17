"""Small targeted edits to the shared prototypes/gleba.lua for the HD Mire
Stalker (only the stalker's lines). Re-reads the file and checks every anchor
before writing; refuses if any anchor is missing.
    python3 patch_gleba.py <mod_root> [--check]
"""
import sys, os

root = sys.argv[1]
check = "--check" in sys.argv
p = os.path.join(root, "prototypes", "gleba.lua")
s = open(p).read()

EDITS = [
    ('local FS = require("prototypes.sounds")\n',
     'local FS = require("prototypes.sounds")\n'
     'local HDS = require("prototypes.hd.stalker")   -- Mire Stalker HD sprites (detail round; 1.3x the old size)\n'),
    ('''local STALKER = {
    height = 2.0,             -- torso drawn this high over its centre
    hip = 1.6,                -- hip mount radius (projected)
    foot = 5.4,               -- foot rest radius''',
     '''local K = HDS.size            -- 1.3: legs, reach and boxes grow with the HD body
local STALKER = {
    height = HDS.height,      -- torso drawn this high over its centre (0.707 x its 3D height)
    hip = 1.6 * K,            -- hip mount radius (projected; HDS.mounts has the exact hips)
    foot = 5.4 * K,           -- foot rest radius'''),
    ('''    minimal_step_size = 1.4,
    stretch_force_scalar = 1.5,
    initial_movement_speed = 0.06 * speed,
    movement_acceleration = 0.03 * speed,
    base_position_selection_distance = 5.5,
    movement_based_position_selection_distance = 4,
    knee_height = 2.4,
    knee_distance_factor = 0.42,
    ankle_height = 0.25,''',
     '''    minimal_step_size = 1.4 * K,
    stretch_force_scalar = 1.5,
    initial_movement_speed = 0.06 * speed * K,     -- longer legs swing further: same walking pace
    movement_acceleration = 0.03 * speed * K,
    base_position_selection_distance = 5.5 * K,
    movement_based_position_selection_distance = 4 * K,
    knee_height = 2.4 * K,
    knee_distance_factor = 0.42,
    ankle_height = 0.25 * K,'''),
    ('''    graphics_set = {
        upper_part = leg_part(S.leg_thigh),
        lower_part = leg_part(S.leg_shin),
        upper_part_shadow = leg_part(S.leg_thigh, true),
        lower_part_shadow = leg_part(S.leg_shin, true),
        joint = sheet(S.leg_knee, "stalker"),
        joint_shadow = sheet(S.leg_knee, "stalker", { draw_as_shadow = true }),
        joint_render_layer = "under-elevated",
        foot = sheet(S.leg_foot, "stalker"),
        foot_shadow = sheet(S.leg_foot, "stalker", { draw_as_shadow = true }),
    },''',
     '''    graphics_set = HDS.leg_graphics_set(),'''),
    ('''            mount_position = { math.sin(a) * STALKER.hip, -math.cos(a) * STALKER.hip * 0.8 + 0.25 },''',
     '''            mount_position = HDS.mounts[i] or { math.sin(a) * STALKER.hip, -math.cos(a) * STALKER.hip * 0.8 + 0.25 },'''),
    ('''local function torso(mad)
    local glow = mad and { 0.55, 1.0, 0.95 } or { 0.25, 1.0, 0.85 }     -- mad: a notch hotter''',
     '''local function torso(mad)
    if HDS.torso then return HDS.torso(mad) end   -- HD: mad has its own, much hotter glow sheet
    local glow = mad and { 0.55, 1.0, 0.95 } or { 0.25, 1.0, 0.85 }     -- mad: a notch hotter'''),
    ('''local function crown_life(mad)
    local out = {''',
     '''local function crown_life(mad)
    if HDS.crown_life then return HDS.crown_life(mad) end
    local out = {'''),
    ('''        collision_box = { { -1.5, -1.5 }, { 1.5, 1.5 } },
        collision_mask = { layers = {} },
        sticker_box = { { -1.5, -1.5 }, { 1.5, 1.5 } },
        selection_box = { { -2.2, -2.2 }, { 2.2, 2.2 } },
        drawing_box_vertical_extension = 3,''',
     '''        collision_box = { { -1.5 * K, -1.5 * K }, { 1.5 * K, 1.5 * K } },
        collision_mask = { layers = {} },
        sticker_box = { { -1.5 * K, -1.5 * K }, { 1.5 * K, 1.5 * K } },
        selection_box = { { -2.2 * K, -2.2 * K }, { 2.2 * K, 2.2 * K } },
        drawing_box_vertical_extension = 3 * K,'''),
    ('''        selection_box = { { -2, -2 }, { 2, 2 } },
        selectable_in_game = false,
        time_before_removed = 60 * 45,''',
     '''        selection_box = { { -2 * K, -2 * K }, { 2 * K, 2 * K } },
        selectable_in_game = false,
        time_before_removed = 60 * 45,'''),
    ('''        animation = { layers = {
            sheet(S.corpse, "stalker"),
            S.corpse_shadow and sheet(S.corpse_shadow, "stalker", { draw_as_shadow = true }) or nil,
        } },''',
     '''        animation = { layers = HDS.corpse_layers() or {
            sheet(S.corpse, "stalker"),
            S.corpse_shadow and sheet(S.corpse_shadow, "stalker", { draw_as_shadow = true }) or nil,
        } },'''),
]
missing = [a for a, _ in EDITS if s.count(a) != 1]
if missing:
    for a in missing:
        print("ANCHOR missing or ambiguous (%d):" % s.count(a), a.splitlines()[0])
    sys.exit(1)
if check:
    print("all %d anchors present" % len(EDITS))
    sys.exit(0)
for a, b in EDITS:
    s = s.replace(a, b)
open(p, "w").write(s)
print("patched", p)
