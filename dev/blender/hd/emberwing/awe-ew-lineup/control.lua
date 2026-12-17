-- Remote "ew-lineup": setup(daytime) builds the lineup on Vulcanus;
-- shoot(zoom, daytime, file, w, h) takes a screenshot of it (ALT mode on).
local LINE = {
    { "awe-emberwing-calm", -7, 0 }, { "awe-emberwing", -2.5, 0 }, { "awe-ew-old", 2, 0 },
    { "medium-spitter", 6.5, 1 }, { "destroyer", 9.5, 0.5, "player" }, { "defender", 11.5, 0.5, "player" },
}

local function land(s, x, y)
    local a = { { x - 16, y - 8 }, { x + 16, y + 8 } }
    return s.count_tiles_filtered { area = a, name = { "lava", "lava-hot" }, limit = 1 } == 0
        and s.count_tiles_filtered { area = a, collision_mask = "water_tile", limit = 1 } == 0
        and s.count_entities_filtered { area = a, type = "cliff", limit = 1 } == 0
end

local I = {}

function I.setup(daytime)
    local s = game.planets.vulcanus.surface or game.planets.vulcanus.create_surface()
    s.request_to_generate_chunks({ 0, 0 }, 7)
    s.force_generate_chunk_requests()
    s.freeze_daytime = true
    s.daytime = daytime or 0
    local c
    for r = 0, 200, 6 do
        for k = 0, math.max(0, r - 1) do
            local ang = k / math.max(1, r) * 2 * math.pi
            local x, y = math.floor(math.cos(ang) * r), math.floor(math.sin(ang) * r)
            if land(s, x, y) then c = { x = x, y = y }; break end
        end
        if c then break end
    end
    if not c then log("EW_LINEUP no land"); return end
    for _, e in pairs(s.find_entities_filtered { position = c, radius = 40, force = { "enemy", "player" } }) do
        if e.type ~= "character" then e.destroy() end
    end
    for _, e in pairs(s.find_entities_filtered { area = { { c.x - 20, c.y - 12 }, { c.x + 20, c.y + 12 } },
        type = { "tree", "plant", "simple-entity", "corpse", "unit-spawner", "turret" } }) do e.destroy() end
    game.forces.enemy.set_cease_fire(game.forces.player, true)
    game.forces.player.set_cease_fire(game.forces.enemy, true)
    for _, l in pairs(LINE) do
        local u = s.create_entity { name = l[1], position = { c.x + l[2], c.y + l[3] }, force = l[4] or "enemy", direction = defines.direction.south }
        if u and u.commandable then
            u.commandable.set_command { type = defines.command.stop, distraction = defines.distraction.none, ticks_to_wait = 60 * 600 }
        end
        if not u then log("EW_LINEUP could not place " .. l[1]) end
    end
    storage.c, storage.si = c, s.index
    local p = game.players[1]
    p.set_controller { type = defines.controllers.spectator }
    p.teleport({ c.x + 2, c.y - 1 }, s)
    log("EW_LINEUP ready at " .. c.x .. "," .. c.y)
    return c
end

function I.shoot(zoom, daytime, file, w, h)
    local s = game.get_surface(storage.si)
    game.take_screenshot { player = game.players[1], surface = s, position = { storage.c.x + 2.5, storage.c.y - 0.6 },
        resolution = { w or 1600, h or 640 }, zoom = zoom, path = file, hide_clouds = true, hide_fog = true, force_render = true,
        show_entity_info = true, daytime = daytime, anti_alias = false }
    log("EW_LINEUP shot " .. file)
end

remote.add_interface("ew-lineup", I)
