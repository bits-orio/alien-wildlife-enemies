-- Filming scenes for the Cinder Mite and the Emberwing (Vulcanus), built
-- around a centre `c` (open country next to the player, or a pocket a host
-- carved). Variants:
--   "wave"     (default) a small base behind a stone wall line;
--              12 mites out of the land to the west go around the wall for it
--   "closeup"  a belt, furnaces and a pole; 5 mites stay calm for 6 s,
--              then flare up and attack
--   "death"    8 mites into four uranium turrets
--   "flyer"    a full wall line, the base behind it; 6 emberwings drop
--              west of it and fly over it
--   "turrets"  as flyer with gun turrets behind the wall
--   "flyer_closeup" 3 emberwings circle calm for 5 s, then hunt
--   "mixed"    wave and flight together
--   "compare"  a calm mite and emberwing standing next to small and medium
--              biters (cease-fire), for stills
local scene = require("scripts.scenes.scene")
local cinder = require("scripts.creatures.cinder")

local demo = {}

local HW, HH = 26, 18

local function closeup_props(put)
    for y = -3, 3 do
        local b = put("transport-belt", 2.5, y + 0.5, defines.direction.south)
        if b then b.get_transport_line(1).insert_at_back({ name = "iron-plate", count = 1 }) end
    end
    for k = 0, 1 do scene.furnace(put, 5 + k * 2.5, 0) end
    put("small-electric-pole", 4, -3)
    put("stone-wall", 0.5, -2.5); put("stone-wall", 0.5, 3.5)
end

local function base_props(put, variant)
    -- the wall line: a partial line (wave: mites go around it) or a long
    -- one (flyers: only flying gets over it)
    local full = variant == "flyer" or variant == "turrets" or variant == "mixed"
    local y0, y1 = -6, 6
    if full then y0, y1 = -14, 14 end
    scene.wall_column(put, -3, y0, y1)
    scene.belt(put, 1.5, -8, 8)
    for _, y in pairs({ -5.5, -1.5, 2.5 }) do scene.assembler(put, 4.5, y) end
    for k = 0, 2 do scene.furnace(put, 8.5 + k * 2.5, -4) end
    for _, p in pairs({ { 3, -8 }, { 3, -1 }, { 3, 5 }, { 7.5, 1 }, { 11, 4 } }) do put("small-electric-pole", p[1], p[2]) end
    local spots, ammo = {}, "piercing-rounds-magazine"
    if variant == "turrets" then spots, ammo = { { 6, 6 }, { 9, -8 } }, "firearm-magazine"
    elseif variant == "death" then spots, ammo = { { 4, 7 }, { 7, -8 }, { 10, 4 }, { 0, 9 } }, "uranium-rounds-magazine" end
    scene.turrets(put, spots, ammo, 100)
end

local function build(put, variant)
    if variant == "compare" then return end
    scene.power(put, 13, 7)
    if variant == "closeup" or variant == "flyer_closeup" then return closeup_props(put) end
    base_props(put, variant)
end

local function start(surface, c, player, variant, info)
    local west = scene.edge(surface, c, -1, 0, 30)
    local target = { x = c.x + 5, y = c.y }
    if variant == "wave" or variant == "death" or variant == "mixed" then
        info.mites = cinder.wave(surface, target, variant == "death" and 8 or 12, { origin = west })
    elseif variant == "closeup" then
        local o = scene.edge(surface, c, 0, -1, 30)
        info.mites = cinder.wave(surface, { x = c.x + 4, y = c.y }, 5, { origin = o, gather_ticks = 60 * 6 })
        player.teleport({ c.x + 2, c.y }, surface)
    end
    if variant == "flyer" or variant == "turrets" or variant == "mixed" then
        info.wings = cinder.flyer(surface, target, 6, { vent = { x = c.x - 8.5, y = c.y + 0.5 } })
    elseif variant == "flyer_closeup" then
        info.wings = cinder.flyer(surface, { x = c.x + 5, y = c.y }, 3, { vent = { x = c.x - 1.5, y = c.y + 0.5 }, circle_ticks = 60 * 5 })
        player.teleport({ c.x + 2, c.y }, surface)
    elseif variant == "compare" then
        info.units = scene.lineup(surface, { x = c.x - 6, y = c.y + 2 }, {
            { "awe-cinder-mite-calm", 0, 0 }, { "awe-cinder-mite", 2.5, 0 }, { "small-biter", 5, 0 },
            { "medium-biter", 7.5, 0 }, { "awe-emberwing-calm", 10, 0 }, { "awe-emberwing", 12.5, 0 } }, player.force)
        player.teleport({ c.x, c.y + 3 }, surface)
    end
end

function demo.run(player, variant, surface, c)
    variant = variant or "wave"
    if not cinder.ready() then return "cinder wildlife needs Space Age" end
    cinder.stop_all()
    scene.clear(surface, c, HW, HH)
    game.forces.enemy.set_cease_fire(player.force, false)
    build(scene.builder(surface, c, player.force), variant)
    player.teleport({ c.x + 2, c.y + 9 }, surface)
    if player.character then player.character.destructible = false end
    player.force.chart(surface, scene.area(c, HW, HH))
    local info = { x = c.x, y = c.y, variant = variant, rocks = scene.blocking(surface, c, HW, HH) }
    start(surface, c, player, variant, info)
    local walls = scene.walls(surface, c, HW, HH)
    storage.cinder.demo = { si = surface.index, center = c, rocks = info.rocks, walls = walls,
        buildings = scene.buildings(surface, c, HW, HH) }
    log("AWE cinder demo " .. variant .. " at " .. c.x .. "," .. c.y .. " walls " .. walls)
    return info
end

function demo.check()
    local d = storage.cinder and storage.cinder.demo
    if not d then return nil end
    local surface = game.get_surface(d.si)
    local c = d.center
    local walls, hurt = scene.walls(surface, c, HW, HH)
    local function n(names) return surface.count_entities_filtered { area = scene.area(c, HW, HH), name = names } end
    return {
        x = c.x, y = c.y,
        rocks_before = d.rocks, rocks_now = scene.blocking(surface, c, HW, HH),
        walls_before = d.walls, walls_now = walls, walls_hurt = hurt,
        buildings_before = d.buildings, buildings_now = scene.buildings(surface, c, HW, HH),
        mites = n({ "awe-cinder-mite", "awe-cinder-mite-calm" }),
        wings = n({ "awe-emberwing", "awe-emberwing-calm" }),
        out = cinder.count() + cinder.ember.count(),
        corpses = n({ "awe-cinder-mite-corpse", "awe-emberwing-corpse" }),
    }
end

return demo
