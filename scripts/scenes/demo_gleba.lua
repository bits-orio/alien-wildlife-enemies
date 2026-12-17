-- Filming scenes for the Gleba wildlife, built around a centre `c` (open
-- country next to the player, or a pocket a host carved): a small base
-- across the crossing line (belts, assemblers, furnaces, a wall), gun
-- turrets beside it, then an encounter. Variants:
--   "default"  stalker, intensity 2, with its swarm; two turrets
--   "swarm"    skitterers only, out of the land to the west; two turrets
--   "kill"     weak stalker vs four uranium turrets: it dies
--   "exit"     stalker alone, no turrets: a clean crossing
--   "collapse", "walls"  as default (a host may switch its hazards on)
--   "compare"  a stalker standing next to the vanilla big stomper and big
--              strafer, cease-fire, for stills
--   "pose"     a lone stalker standing still
--   "showcase" turrets only in the east third: calm first, then hunting
--   "flyers"   six Bloat Flies drop west of the wall line and go for the
--              furnaces behind it; no turrets
--   "flyers-turrets"  the same, with turrets by the furnaces
--   "flycompare"  calm and hunting flies, a skitterer and vanilla pentapods
--              standing still, cease-fire, for stills
local scene = require("scripts.scenes.scene")
local gleba = require("scripts.creatures.gleba")

local demo = {}

local HW, HH = 26, 18

local TURRETS = {
    kill = { { { -2, -7 }, { 4, 7 }, { -6, 6 }, { 9, -6 } }, "uranium-rounds-magazine" },
    exit = { {} }, flyers = { {} }, flycompare = { {} }, compare = { {} }, pose = { {} },
    ["flyers-turrets"] = { { { 13, -3 }, { 12, 4 } }, "firearm-magazine" },
    showcase = { { { 6, -5 }, { 8, 6 } } },
}

local function build_props(put, variant)
    scene.power(put, -12, 9)
    for _, p in pairs({ { -10, 7 }, { -5, 3 }, { 1, 3 }, { 7, 3 }, { -5, -3 }, { 7, -3 } }) do put("small-electric-pole", p[1], p[2]) end
    scene.belt(put, -8.5, -9, 9)
    for _, x in pairs({ -4.5, -1.5, 1.5 }) do scene.assembler(put, x, 0.5) end
    scene.wall_column(put, 5, -5, 5)
    for k = 0, 2 do scene.furnace(put, 9 + k * 2.5, 0) end
    local t = TURRETS[variant] or { { { -2, -7 }, { 4, 7 } } }
    scene.turrets(put, t[1], t[2] or "piercing-rounds-magazine", 100)
end

local function start_swarm(surface, c, info)
    -- out of the land to the west, toward the machines
    local origin = scene.edge(surface, c, -1, 0, 30)
    local sw = origin and gleba.swarm.start(surface, origin, { x = c.x, y = c.y }, 20, { fight_ticks = 60 * 14 })
    info.started, info.origin = sw ~= nil, origin
    info.cam = origin and { x = (origin.x + c.x) / 2, y = c.y }
end

local function start_flyers(surface, c, info)
    -- they drop west of the wall line and go for the furnaces behind it
    local n = gleba.fly.start(surface, { x = c.x + 11, y = c.y }, 6, { drop = { x = c.x - 3, y = c.y }, life = 60 * 30 })
    info.started, info.flies = n > 0, n
end

local function start_stalker(surface, c, variant, info)
    local intensity = (variant == "kill" or variant == "exit") and 1 or 2
    local w = gleba.walker.start(surface, { x = c.x, y = c.y }, intensity,
        { orientation = 0.25, strict = true, salt = 5151, warn_ticks = 150 })
    if w then
        w.swarm_size = variant == "exit" and 0 or (variant == "kill" and 4 or 8)
        info.entry, info.exit, info.id = w.entry, w.exit, w.id
    end
    info.started = w ~= nil
end

local function start(surface, c, player, variant, info)
    if variant == "swarm" then return start_swarm(surface, c, info) end
    if variant == "flyers" or variant == "flyers-turrets" then return start_flyers(surface, c, info) end
    if variant == "flycompare" then
        info.units = scene.lineup(surface, c, { { gleba.fly.CALM, -6, -2 }, { gleba.fly.UNIT, -3.5, -1 },
            { "small-strafer-pentapod", 1, -2 }, { "small-wriggler-pentapod", 4, -1 }, { "big-wriggler-pentapod", 6, -2 },
            { "awe-gleba-skitterer", -8, 1 } }, player.force)
    elseif variant == "compare" or variant == "pose" then
        local list = { { "awe-gleba-stalker-2", -12, -2 } }
        if variant == "compare" then
            list[2] = { "big-stomper-pentapod", 0, -2 }
            list[3] = { "big-strafer-pentapod", 12, -2 }
        end
        info.units = scene.lineup(surface, c, list, player.force)
    else
        return start_stalker(surface, c, variant, info)
    end
    info.started = #info.units > 0
end

function demo.run(player, variant, surface, c)
    variant = variant or "default"
    if not gleba.ready() then return "gleba wildlife needs Space Age" end
    gleba.walker.stop_all()
    gleba.swarm.stop_all()
    gleba.fly.stop_all()
    scene.clear(surface, c, HW, HH)
    game.forces.enemy.set_cease_fire(player.force, false)
    build_props(scene.builder(surface, c, player.force), variant)
    player.teleport({ c.x + 1, c.y + 10 }, surface)
    if player.character then player.character.destructible = false end
    local info = { x = c.x, y = c.y, variant = variant, rocks = scene.blocking(surface, c, HW + 2, HH + 2) }
    start(surface, c, player, variant, info)
    local walls = scene.walls(surface, c, HW, HH)
    storage.gleba.demo = { si = surface.index, center = c, rocks = info.rocks, walls = walls,
        buildings = scene.buildings(surface, c, HW, HH) }
    log("AWE gleba demo " .. variant .. " at " .. c.x .. "," .. c.y .. " walls " .. walls .. " started " .. tostring(info.started))
    return info
end

-- Walls, buildings and creatures around the scene now vs. when it was built.
function demo.check()
    local d = storage.gleba and storage.gleba.demo
    if not d then return nil end
    local surface = game.get_surface(d.si)
    local c = d.center
    local walls, hurt = scene.walls(surface, c, HW, HH)
    local swarm, fly = gleba.swarm, gleba.fly
    local out = {
        rocks_before = d.rocks, rocks_now = scene.blocking(surface, c, HW + 2, HH + 2),
        walkers = gleba.walker.count(), swarms = swarm.count(),
        buildings_before = d.buildings, buildings_now = scene.buildings(surface, c, HW, HH),
        walls_before = d.walls, walls_now = walls, walls_hurt = hurt,
        critters = surface.count_entities_filtered { name = { swarm.UNIT, swarm.MAD } },
        flies = surface.count_entities_filtered { name = { fly.UNIT, fly.CALM } },
        flights = fly.count(), stalkers = {},
    }
    for id, w in pairs(storage.gleba.walkers) do
        local u = w.unit
        local live = u and u.valid
        out.stalkers[#out.stalkers + 1] = { id = id, phase = w.phase, hunting = w.hunting or false,
            hp = live and math.floor(u.health) or nil, x = live and u.position.x or nil, y = live and u.position.y or nil }
    end
    return out
end

return demo
