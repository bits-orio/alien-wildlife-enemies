-- Every creature of a region beside a little factory in open country, for
-- stills and quick checks:
--   mood "calm"  the calm twins standing still (cease-fire)
--   mood "mad"   the hunting twins, let loose on the factory
--   mood "boss"  the region's boss summoned through the registry (the wyrm
--                crosses, the stalker and hulk break out, the mimic unfolds)
-- Vulcanus's boss has no unit to stand still: calm and mad start its crossing.
local scene = require("scripts.scenes.scene")
local registry = require("scripts.registry")

local showcase = {}

local HW, HH = 20, 14

local CAST = {
    vulcanus = { { "awe-cinder-mite-calm", "awe-cinder-mite", -6, 3 }, { "awe-emberwing-calm", "awe-emberwing", -2, 3 } },
    gleba = { { "awe-gleba-skitterer", "awe-gleba-skitterer-mad", -7, 3 }, { "awe-gleba-bloatfly-calm", "awe-gleba-bloatfly", -3, 3 },
        { "awe-gleba-stalker-2", "awe-gleba-stalker-2-mad", 3, 4 } },
    fulgora = { { "awe-scrap-skitter-calm", "awe-scrap-skitter", -7, 3 }, { "awe-arc-wraith-calm", "awe-arc-wraith", -3, 3 },
        { "awe-scrap-mimic-calm", "awe-scrap-mimic", 2, 4 } },
    aquilo = { { "awe-rime-crawler-calm", "awe-rime-crawler", -7, 3 }, { "awe-shard-harrier-calm", "awe-shard-harrier", -3, 3 },
        { "awe-glacier-hulk-calm-2", "awe-glacier-hulk-2", 3, 4 } },
}

local function factory(surface, c, force)
    local put = scene.builder(surface, c, force)
    scene.power(put, 9, -6)
    scene.belt(put, -1.5, -6, -2)
    scene.assembler(put, 2.5, -4.5)
    scene.assembler(put, 6.5, -4.5)
    scene.furnace(put, 10, -3)
    put("small-electric-pole", 4.5, -2.5)
    put("small-electric-pole", 8.5, -2.5)
    scene.turrets(put, { { 12, 1 } }, "firearm-magazine", 10)
end

local function cast(surface, c, region, mood, force)
    local list = {}
    for _, e in pairs(CAST[region] or {}) do
        list[#list + 1] = { mood == "mad" and e[2] or e[1], e[3], e[4] }
    end
    local units = scene.lineup(surface, c, list, force)
    if mood == "mad" then
        game.forces.enemy.set_cease_fire(force, false)
        for _, u in pairs(surface.find_entities_filtered { area = scene.area(c, HW, HH), force = "enemy", type = { "unit", "spider-unit" } }) do
            if u.commandable then
                u.commandable.set_command { type = defines.command.attack_area, destination = { c.x + 4, c.y - 4 }, radius = 10,
                    distraction = defines.distraction.by_anything }
            end
        end
    end
    return units
end

function showcase.run(player, region, mood)
    mood = mood or "calm"
    local surface = player.surface
    local c = scene.spot(player, HW, HH)
    scene.clear(surface, c, HW, HH)
    game.forces.enemy.set_cease_fire(player.force, mood == "calm")
    player.force.set_cease_fire("enemy", mood == "calm")   -- calm stills: the turret holds fire too
    factory(surface, c, player.force)
    local out = { x = c.x, y = c.y, region = region, mood = mood }
    if mood ~= "boss" then out.units = cast(surface, c, region, mood, player.force) end
    if mood == "boss" or region == "vulcanus" then
        out.boss = registry.boss(region, surface, { x = c.x + 2, y = c.y }, 2)
    end
    player.teleport({ c.x, c.y + 8 }, surface)
    log("AWE showcase " .. region .. " " .. mood .. " at " .. c.x .. "," .. c.y)
    return out
end

return showcase
