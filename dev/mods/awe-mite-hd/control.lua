-- AWE Cinder Mite HD evidence rig (dev/rig.sh with RIG_MODS=dev/mods/awe-mite-hd).
-- Remote interface "awe-mite-hd":
--   lineup(planet, daytime)  clear a patch, spawn new calm, new mad, old mite,
--                            small and medium biter in a row (all held still)
--   shoot(file, zoom, daytime, w, h)  screenshot of the lineup, ALT mode on
--   clip_prep()              Vulcanus: a small factory beside a wall, calm mites
--   clip_go(mad_after_s)     after mad_after_s seconds the mites turn mad and bite
local CAST = { "awe-cinder-mite-calm", "awe-cinder-mite", "awe-old-cinder-mite", "small-biter", "medium-biter" }

script.on_init(function()
    storage.hd = {}
end)

local function ok_land(s, x, y, hw, hh)
    local area = { { x - hw, y - hh }, { x + hw, y + hh } }
    return s.count_tiles_filtered { area = area, collision_mask = "water_tile", limit = 1 } == 0
        and s.count_entities_filtered { area = area, type = "cliff", limit = 1 } == 0
end

local function find(s, hw, hh)
    for r = 0, 240, 8 do
        for k = 0, math.max(0, r - 1) do
            local a = k / math.max(1, r) * 2 * math.pi
            local x, y = math.floor(math.cos(a) * r), math.floor(math.sin(a) * r)
            if ok_land(s, x, y, hw, hh) then return { x = x, y = y } end
        end
    end
end

local function hold(u)
    if u and u.valid and u.commandable then
        u.commandable.set_command { type = defines.command.stop, distraction = defines.distraction.none, ticks_to_wait = 60 * 3600 }
    end
end

local function surface_of(planet)
    local p = game.planets[planet]
    local s = p.surface or p.create_surface()
    s.request_to_generate_chunks({ 0, 0 }, 5)
    s.force_generate_chunk_requests()
    return s
end

local function quiet()
    if remote.interfaces["awe-dev"] and remote.interfaces["awe-dev"].stop_all then remote.call("awe-dev", "stop_all") end
    game.forces.enemy.set_cease_fire(game.forces.player, true)
    game.forces.player.set_cease_fire(game.forces.enemy, true)
    game.map_settings.enemy_expansion.enabled = false
end

local function clear(s, c, hw, hh)
    local area = { { c.x - hw, c.y - hh }, { c.x + hw, c.y + hh } }
    for _, e in pairs(s.find_entities_filtered { area = area }) do
        if e.valid and e.type ~= "character" then e.destroy() end
    end
end

local function view(s, c, zoom)
    local p = game.players[1]
    if p.controller_type ~= defines.controllers.spectator then
        if p.character then p.character.destructible = false end
        p.set_controller { type = defines.controllers.spectator }
    end
    p.teleport({ c.x, c.y }, s)
    p.zoom = zoom or 1
    local gv = p.game_view_settings
    gv.show_entity_info = true   -- ALT mode
    for _, k in pairs({ "show_controller_gui", "show_minimap", "show_research_info", "show_entity_tooltip", "show_side_menu",
                        "show_map_view_options", "show_quickbar", "show_shortcut_bar", "show_alert_gui", "show_tool_bar" }) do
        pcall(function() gv[k] = false end)
    end
    p.clear_console()
    storage.hd.clear_tick = game.tick + 30
end

local I = {}

function I.lineup(planet, daytime)
    quiet()
    local s = surface_of(planet)
    s.freeze_daytime = true
    s.daytime = daytime or 0
    local c = find(s, 12, 6)
    clear(s, c, 14, 8)
    if planet == "nauvis" then
        local tiles = {}
        for x = -14, 14 do for y = -8, 8 do tiles[#tiles + 1] = { name = "landfill", position = { c.x + x, c.y + y } } end end
        s.set_tiles(tiles)
        for _, e in pairs(s.find_entities_filtered { area = { { c.x - 14, c.y - 8 }, { c.x + 14, c.y + 8 } }, type = { "tree", "simple-entity", "fish", "plant" } }) do e.destroy() end
        if s.destroy_decoratives then s.destroy_decoratives { area = { { c.x - 14, c.y - 8 }, { c.x + 14, c.y + 8 } } } end
    end
    for _, ch in pairs(s.find_entities_filtered { type = "character", area = { { c.x - 20, c.y - 12 }, { c.x + 20, c.y + 12 } } }) do
        ch.teleport({ c.x + 60, c.y + 30 })
    end
    for i, name in pairs(CAST) do
        local pos = { c.x - 6 + (i - 1) * 3, c.y }
        local u = s.create_entity { name = name, position = pos, force = "enemy", direction = defines.direction.southwest }
        hold(u)
    end
    storage.hd.c, storage.hd.si = c, s.index
    view(s, c, 1)
    log("AWE_MITE_HD lineup " .. planet .. " at " .. c.x .. "," .. c.y)
    return c
end

function I.shoot(file, zoom, daytime, w, h)
    local s = game.get_surface(storage.hd.si)
    local c = storage.hd.c
    game.take_screenshot { player = game.players[1], surface = s, position = { c.x, c.y - 0.3 }, resolution = { w or 1280, h or 720 },
        zoom = zoom, path = file, daytime = daytime, hide_clouds = true, hide_fog = true, force_render = true,
        show_entity_info = true, anti_alias = true }
    log("AWE_MITE_HD shot " .. file)
end

local function put(s, c, name, x, y, dir, extra)
    local t = { name = name, position = { c.x + x, c.y + y }, force = "player", direction = dir, raise_built = true }
    for k, v in pairs(extra or {}) do t[k] = v end
    return s.create_entity(t)
end

function I.clip_prep()
    quiet()
    local s = surface_of("vulcanus")
    s.freeze_daytime = true
    s.daytime = 0.0
    local c = find(s, 16, 10)
    clear(s, c, 18, 12)
    local eei = put(s, c, "electric-energy-interface", -7.5, -4)
    if eei then eei.power_production = 1e8; eei.electric_buffer_size = 1e8 end
    for _, p in pairs({ { -5.5, -2.5 }, { -1.5, -2.5 }, { 2.5, -2.5 }, { 5.5, -2.5 } }) do put(s, c, "small-electric-pole", p[1], p[2]) end
    for x = -6, 6 do
        local b = put(s, c, "transport-belt", x + 0.5, -0.5, defines.direction.east)
        if b then b.get_transport_line(1).insert_at_back({ name = "iron-plate", count = 1 }) end
    end
    for _, x in pairs({ -3.5, 0.5 }) do
        local a = put(s, c, "assembling-machine-2", x, -4.5)
        if a then a.set_recipe("iron-gear-wheel"); a.insert({ name = "iron-plate", count = 100 }) end
        put(s, c, "inserter", x, -1.5, defines.direction.north)
    end
    put(s, c, "stone-furnace", 4, -4)
    for x = -8, 8 do put(s, c, "stone-wall", x + 0.5, 1.5) end     -- the wall line in front of the factory
    storage.hd.c, storage.hd.si, storage.hd.mites = c, s.index, {}
    for i = 1, 4 do
        local u = s.create_entity { name = "awe-cinder-mite-calm", position = { c.x - 5 + i * 2.2, c.y + 6 + (i % 2) }, force = "enemy",
            direction = defines.direction.north }
        hold(u)
        storage.hd.mites[#storage.hd.mites + 1] = u
    end
    view(s, { x = c.x, y = c.y + 1.5 }, 1.6)
    return c
end

function I.clip_go(mad_after_s)
    storage.hd.mad_tick = game.tick + math.floor((mad_after_s or 6) * 60)
    storage.hd.clear_tick = game.tick + 20     -- wipe the console line of this command
end

script.on_event(defines.events.on_tick, function(e)
    if e.tick == 1 then log("HARNESS_READY tick 1 (awe-mite-hd)") end
    local h = storage.hd
    if h and h.clear_tick and e.tick == h.clear_tick then game.players[1].clear_console() end
    if h and h.clear_tick and e.tick == h.clear_tick + 600 then game.players[1].clear_console() end
    if not (h and h.mad_tick and e.tick == h.mad_tick) then return end
    local s = game.get_surface(h.si)
    game.forces.enemy.set_cease_fire(game.forces.player, false)
    game.forces.player.set_cease_fire(game.forces.enemy, false)
    for i, u in pairs(h.mites) do
        if u.valid then
            local pos = u.position
            u.destroy()
            local m = s.create_entity { name = "awe-cinder-mite", position = pos, force = "enemy" }
            if m and m.commandable then
                -- bite the factory behind the wall: the wall is in the way, so they chew through the gaps and the ends
                m.commandable.set_command { type = defines.command.attack_area, destination = { h.c.x - 3 + i * 1.5, h.c.y - 2 },
                    radius = 6, distraction = defines.distraction.by_anything }
            end
            h.mites[i] = m
        end
    end
    log("AWE_MITE_HD mad tick " .. e.tick)
end)

remote.add_interface("awe-mite-hd", I)
