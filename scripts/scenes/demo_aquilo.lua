-- Filming scenes for the Aquilo wildlife, built around a centre `c` (open
-- country next to the player, or a pocket a host carved). Variants:
--   "crawlers"   a wave of 8 out of the land to the west, calm for 4 s, then hunting
--   "wave"       16 crawlers vs. a base beside a stone wall line
--   "hulk"       the hulk breaks out of the land, calm, then hunts the base
--                (two turrets), ground-pounds, aura and rime
--   "hulk-death" a tier 1 hulk against six uranium-ammo turrets
--   "harrier"    six harriers come down outside a walled yard and fly over
--                the wall at the machines; turrets shoot them down
--   "compare"    the three standing beside a big biter and a big stomper (stills)
--   "pose"       the three alone, standing (stills)
local scene = require("scripts.scenes.scene")
local aquilo = require("scripts.creatures.aquilo")

local demo = {}

local HW, HH = 28, 20

local function crawlers(surface, c, put, info, W)
    scene.base(put, 4, 0)
    local o = scene.edge(surface, c, -1, 0, 30)
    local rec = o and W.start(surface, o, { x = c.x + 2, y = c.y }, 8, { calm_ticks = 240, fight_ticks = 60 * 25 })
    info.started, info.origin = rec ~= nil, o
    info.cam = o and { x = (o.x + c.x) / 2 + 2, y = c.y }
end

local function wave(surface, c, put, info, W)
    scene.base(put, 6, 0)
    scene.wall_column(put, -2, -9, 9)
    scene.turrets(put, { { 11, 6 } }, "firearm-magazine", 20)
    local o = scene.edge(surface, c, -1, 0, 30)
    local rec = o and W.start(surface, o, { x = c.x + 6, y = c.y }, 20, { calm_ticks = 90, fight_ticks = 60 * 30, radius = 20 })
    info.started, info.origin = rec ~= nil, o
    info.cam = { x = c.x + 1, y = c.y }
end

local function hulk(surface, c, put, info, H, variant)
    scene.base(put, 0, 3)
    if variant == "hulk" then
        scene.turrets(put, { { -6, 6 }, { 7, 6 } }, "piercing-rounds-magazine", 40)
    else
        scene.turrets(put, { { -7, 2 }, { 7, 2 }, { -5, 8 }, { 5, 8 }, { -9, -2 }, { 9, -2 } }, "uranium-rounds-magazine", 200)
    end
    local rec = H.start(surface, { x = c.x, y = c.y }, variant == "hulk" and 2 or 1,
        { warn_ticks = 300, calm_ticks = variant == "hulk" and 60 * 7 or 60 * 3, salt = 3 })
    info.started = rec ~= nil
    info.wall = rec and rec.wall
    info.cam = rec and { x = (rec.wall.x + c.x) / 2, y = (rec.wall.y + c.y) / 2 }
end

local function harrier(surface, c, put, info, R)
    -- a walled yard: machines inside a wall ring, turrets inside
    scene.base(put, 7, 0)
    for x = -1, 15 do put("stone-wall", x + 0.5, -8.5); put("stone-wall", x + 0.5, 8.5) end
    scene.wall_column(put, -2, -8, 8)
    scene.turrets(put, { { 12, -5 }, { 12, 5 } }, "firearm-magazine", 30)
    local rec = R.start(surface, { x = c.x - 9, y = c.y }, 6, { target = { x = c.x + 6, y = c.y }, radius = 12, fight_ticks = 60 * 30 })
    info.started = rec ~= nil
    info.cam = { x = c.x + 1, y = c.y }
end

local function lineup(surface, c, player, info, variant)
    local W, H, R = aquilo.wave_mod, aquilo.hulk_mod, aquilo.harrier_mod
    local list = { { W.CALM, -10, 2.5 }, { H.name(2, false), -4, 3 }, { R.CALM, 3, 2.5 } }
    if variant == "compare" then
        list[#list + 1] = { "big-biter", 8, 2.5 }
        list[#list + 1] = { "big-stomper-pentapod", 16, 3 }
    end
    info.units = scene.lineup(surface, c, list, player.force)
    info.started = #info.units > 0
    info.cam = { x = c.x + 3, y = c.y }
end

function demo.run(player, variant, surface, c)
    variant = variant or "crawlers"
    aquilo.stop()
    scene.clear(surface, c, HW, HH)
    game.forces.enemy.set_cease_fire(player.force, false)
    local put = scene.builder(surface, c, player.force)
    local info = { x = c.x, y = c.y, variant = variant }
    player.teleport({ c.x, c.y + 6 }, surface)
    if player.character then player.character.destructible = false end
    local W, H, R = aquilo.wave_mod, aquilo.hulk_mod, aquilo.harrier_mod
    if variant == "crawlers" then crawlers(surface, c, put, info, W)
    elseif variant == "wave" then wave(surface, c, put, info, W)
    elseif variant == "hulk" or variant == "hulk-death" then hulk(surface, c, put, info, H, variant)
    elseif variant == "harrier" then harrier(surface, c, put, info, R)
    elseif variant == "compare" or variant == "pose" then lineup(surface, c, player, info, variant) end
    local walls = scene.walls(surface, c, HW, HH)
    storage.aquilo_demo = { si = surface.index, center = c, walls = walls, rocks = scene.blocking(surface, c, HW, HH),
        buildings = scene.buildings(surface, c, HW, HH) }
    log("AWE aquilo demo " .. variant .. " at " .. c.x .. "," .. c.y .. " walls " .. walls .. " started " .. tostring(info.started))
    return info
end

-- Walls, blocking entities and buildings around the scene now vs. when it was built.
function demo.check()
    local d = storage.aquilo_demo
    if not d then return nil end
    local surface = game.get_surface(d.si)
    local c = d.center
    local walls, hurt = scene.walls(surface, c, HW, HH)
    return {
        walls_before = d.walls, walls_now = walls, walls_hurt = hurt,
        rocks_before = d.rocks, rocks_now = scene.blocking(surface, c, HW, HH),
        buildings_before = d.buildings, buildings_now = scene.buildings(surface, c, HW, HH),
    }
end

return demo
