-- Glacier Hulk HD evidence rig (dev only), used with dev/rig.sh and awe-film:
--   prep(daytime, zoom)        awe-film prep on Aquilo, scene centre kept here
--   lineup(orientation)        new hulk calm and
--                              mad, the old hulk, a behemoth biter and a big
--                              stomper in a row on snow, standing still
--   shoot(daytime, zoom, file, w, h, dx, dy)   screenshot centred on the row
--   clip_setup()               a calm hulk east of the base wall, camera on it
--   clip_mad()                 swap it to its mad twin and send it at the wall
local I = {}

-- awe-film's storage is its own: keep the scene centre here
local function film() return storage.scene end

function I.prep(daytime, zoom)
    local c = remote.call("awe-film", "prep", "aquilo", daytime or 0, zoom or 1.2)
    if not c then return false end
    storage.scene = { c = { x = c.x, y = c.y }, si = game.planets.aquilo.surface.index }
    log("AWE_HD_RIG prep " .. c.x .. "," .. c.y)
    return true
end

local ROW = {
    { "awe-glacier-hulk-calm-2", -15 },
    { "awe-glacier-hulk-2", -8 },
    { "awe-hd-old-glacier-hulk", -1 },
    { "behemoth-biter", 6 },
    { "big-stomper-pentapod", 20 },
}
local ROW_DY = 14

local function snowfield(s, c)
    local tiles = {}
    for x = -26, 34 do
        for y = ROW_DY - 7, ROW_DY + 7 do
            tiles[#tiles + 1] = { name = ((x * 7 + y * 3) % 11 == 0) and "snow-crests" or "snow-flat", position = { c.x + x, c.y + y } }
        end
    end
    s.set_tiles(tiles, true, false, true, false)
    for _, e in pairs(s.find_entities_filtered { area = { { c.x - 28, c.y + ROW_DY - 9 }, { c.x + 36, c.y + ROW_DY + 9 } } }) do
        if e.valid and e.type ~= "character" and e.force.name ~= "player" then e.destroy() end
    end
end

local function hold(u, orientation)
    if not (u and u.valid) then return end
    if u.commandable then
        u.commandable.set_command { type = defines.command.stop, distraction = defines.distraction.none, ticks_to_wait = 60 * 3600 }
    end
    pcall(function() u.orientation = orientation end)
end

function I.lineup(orientation)
    local f = film()
    local s = game.get_surface(f.si)
    local c = f.c
    remote.call("awe-dev", "stop_all")
    for _, e in pairs(s.find_entities_filtered { position = c, radius = 90, force = "enemy" }) do e.destroy() end
    for _, e in pairs(s.find_entities_filtered { position = c, radius = 90, type = { "corpse", "item-entity", "fire" } }) do e.destroy() end
    game.forces.enemy.set_cease_fire(game.forces.player, true)
    game.forces.player.set_cease_fire(game.forces.enemy, true)
    snowfield(s, c)
    storage.row = {}
    for _, r in pairs(ROW) do
        local name, dx = r[1], r[2]
        if prototypes.entity[name] then
            local u = s.create_entity { name = name, position = { c.x + dx, c.y + ROW_DY }, force = "enemy",
                direction = defines.direction.southwest }
            hold(u, orientation or 0.625)
            storage.row[#storage.row + 1] = u
        else
            log("AWE_HD_RIG MISSING " .. name)
        end
    end
    log("AWE_HD_RIG lineup " .. #storage.row)
    return #storage.row
end

function I.shoot(daytime, zoom, file, w, h, dx, dy)
    local f = film()
    local s = game.get_surface(f.si)
    for _, u in pairs(storage.row or {}) do hold(u, u.valid and u.orientation or 0.625) end
    game.take_screenshot { player = game.players[1], surface = s, position = { f.c.x + (dx or -1), f.c.y + ROW_DY - 1.5 + (dy or 0) },
        resolution = { w or 1920, h or 1080 }, zoom = zoom, path = file, hide_clouds = true, hide_fog = true, force_render = true,
        show_entity_info = true, daytime = daytime, anti_alias = false }
    log("AWE_HD_RIG shot " .. file)
end

function I.clip_setup(zoom)
    local f = film()
    local s = game.get_surface(f.si)
    local c = f.c
    remote.call("awe-dev", "stop_all")
    for _, e in pairs(s.find_entities_filtered { position = c, radius = 90, force = "enemy" }) do e.destroy() end
    game.forces.enemy.set_cease_fire(game.forces.player, true)
    game.forces.player.set_cease_fire(game.forces.enemy, true)
    local pos = s.find_non_colliding_position("awe-glacier-hulk-calm-1", { c.x + 23, c.y + 1 }, 6, 0.5) or { c.x + 23, c.y + 1 }
    local u = s.create_entity { name = "awe-glacier-hulk-calm-1", position = pos, force = "enemy" }
    hold(u, 0.75)
    storage.clip = u
    local p = game.players[1]
    p.teleport({ c.x + 16, c.y + 1 }, s)
    pcall(function() p.zoom = zoom or 1.4 end)
    p.game_view_settings.show_entity_info = true
    p.clear_console()
    return u and u.valid
end

function I.clip_walk()
    local u = storage.clip
    local f = film()
    if u and u.valid and u.commandable then
        u.commandable.set_command { type = defines.command.go_to_location, destination = { f.c.x + 19, f.c.y + 1 },
            distraction = defines.distraction.none }
    end
    game.players[1].clear_console()
end

function I.clip_mad()
    local u = storage.clip
    local f = film()
    local s = game.get_surface(f.si)
    if not (u and u.valid) then return false end
    local pos, o = u.position, u.orientation
    u.destroy()
    local m = s.create_entity { name = "awe-glacier-hulk-1", position = pos, force = "enemy" }
    pcall(function() m.orientation = o end)
    game.forces.enemy.set_cease_fire(game.forces.player, false)
    game.forces.player.set_cease_fire(game.forces.enemy, false)
    if m and m.commandable then
        m.commandable.set_command { type = defines.command.attack_area, destination = { f.c.x + 13, f.c.y + 1 }, radius = 6,
            distraction = defines.distraction.by_anything }
    end
    storage.clip = m
    game.players[1].clear_console()
    return true
end

-- every call logs its error (console errors never reach the log)
local W = {}
for k, f in pairs(I) do
    W[k] = function(...)
        local ok, r = pcall(f, ...)
        if not ok then log("AWE_HD_RIG ERROR " .. k .. ": " .. tostring(r)) end
        return r
    end
end
script.on_init(function() log("AWE_HD_RIG loaded") end)
remote.add_interface("awe-hd-hulk-rig", W)
