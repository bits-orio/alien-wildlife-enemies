-- Filming scenes for the Magma Wyrm, built around a centre `c` (open
-- country next to the player, or a pocket a host carved). Variants:
--   "default"  intensity 2, two turrets
--   "kill"     four turrets with uranium rounds, a weaker wyrm: it dies mid-crossing
--   "big"      intensity 3, no turrets
--   "calm"     nothing on its line: it crosses calm, then a belt line to hunt
--   "ghost"    no buildings at all; the player is sent 400 tiles away: the
--              crossing must run without hitboxes or visuals
--   "collapse" as default (a host may switch its hazards on)
local scene = require("scripts.scenes.scene")
local crosser = require("scripts.crosser")
local wyrm = require("scripts.creatures.wyrm")

local demo = {}

local HW, HH = 26, 18

local function build_props(put, variant)
    if variant == "ghost" then return end
    -- a wall line across the crossing line (whether it stands is the host rules' business)
    if variant ~= "calm" then scene.wall_column(put, 4, -6, 6) end
    scene.belt(put, variant == "calm" and 10.5 or -2.5, -9, 9)
    if variant ~= "calm" then
        for k = 0, 3 do scene.furnace(put, 7 + k * 2.5, 0) end
        put("small-electric-pole", 6, -2.5)
        put("small-electric-pole", 6, 2.5)
    end
    local ammo, n, spots = "piercing-rounds-magazine", 50, { { -1, -8 }, { 9, 7 } }
    if variant == "kill" then
        spots, ammo, n = { { -1, -8 }, { 9, 7 }, { 2, 8 }, { 13, -7 } }, "uranium-rounds-magazine", 100
    elseif variant == "big" or variant == "calm" then
        spots = {}
    end
    scene.turrets(put, spots, ammo, n)
end

local function stop_wyrms()
    for id, cr in pairs(crosser.list()) do
        if cr.kind == "wyrm" then crosser.stop(id) end
    end
end

function demo.run(player, variant, surface, c)
    variant = variant or "default"
    if not prototypes.entity[wyrm.HITBOX] then return "wyrm needs Space Age" end
    stop_wyrms()
    scene.clear(surface, c, HW - 2, HH - 2)
    game.forces.enemy.set_cease_fire(player.force, false)
    build_props(scene.builder(surface, c, player.force), variant)
    local rocks = scene.blocking(surface, c, HW, HH)
    local voids = surface.count_tiles_filtered { area = scene.area(c, HW, HH), name = "out-of-map" }
    local walls = scene.walls(surface, c, HW, HH)
    player.teleport(variant == "ghost" and { c.x + 400, c.y } or { c.x + 1, c.y + 9.5 }, surface)
    player.force.chart(surface, scene.area(c, HW - 4, HH - 3))
    local intensity = variant == "big" and 3 or variant == "kill" and 1 or 2
    local id, cr = crosser.start("wyrm", surface, { x = c.x, y = c.y }, intensity,
        { orientation = 0.25, salt = 4242, health = variant == "kill" and 1600 or nil })
    storage.wyrm_demo = { si = surface.index, center = c, rocks = rocks, voids = voids, walls = walls, id = id }
    log("AWE wyrm demo " .. variant .. " at " .. c.x .. "," .. c.y .. " blocking " .. rocks .. " id " .. tostring(id))
    return { x = c.x, y = c.y, rocks = rocks, id = id, entry = cr and cr.entry, exit = cr and cr.exit }
end

-- Blocking entities, walls and buildings around the scene now vs. when it was built.
function demo.check()
    local d = storage.wyrm_demo
    if not d then return nil end
    local surface = game.get_surface(d.si)
    local c = d.center
    local area = scene.area(c, HW, HH)
    local function n(name, a) return surface.count_entities_filtered { area = a or area, name = name } end
    local col = { { c.x + 4.5 - 0.4, c.y - 10 }, { c.x + 4.5 + 0.4, c.y + 10 } }
    local walls, damaged = scene.walls(surface, c, HW, HH)
    return {
        x = c.x, y = c.y, id = d.id, active = crosser.count("wyrm"),
        outcome = storage.wyrm_outcome and storage.wyrm_outcome[d.id],
        rocks_before = d.rocks, rocks_now = scene.blocking(surface, c, HW, HH),
        voids_before = d.voids, voids_now = surface.count_tiles_filtered { area = area, name = "out-of-map" },
        walls_before = d.walls, walls_now = walls, walls_damaged = damaged,
        line_walls = n("stone-wall", col), belts = n("transport-belt"), furnaces = n("stone-furnace"),
        corpses = n({ "small-demolisher-corpse", "medium-demolisher-corpse" }),
        ore_on_ground = surface.count_entities_filtered { area = area, type = "item-entity" },
        hitboxes = n(wyrm.HITBOX),
        state = d.id and crosser.state(d.id),
    }
end

function demo.state()
    local d = storage.wyrm_demo
    return d and d.id and crosser.state(d.id)
end

return demo
