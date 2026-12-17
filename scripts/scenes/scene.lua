-- Shared helpers of the dev and filming scenes (scripts/scenes/demo_*.lua).
-- A scene is built around a centre `c` on a surface: in open country next
-- to the player (scene.spot), or where a host carved room for it (a host's
-- own demo calls "awe-dev" demo with the centre it prepared).
local host = require("scripts.host")

local scene = {}

function scene.area(c, hw, hh)
    return { { c.x - hw, c.y - hh }, { c.x + hw, c.y + hh } }
end

-- Remove what the last take left: buildings, enemies, corpses, loot, fire.
-- Neutral things (a host's rock, trees, cliffs) stay.
function scene.clear(surface, c, hw, hh)
    for _, e in pairs(surface.find_entities_filtered { area = scene.area(c, hw, hh) }) do
        if e.valid and e.type ~= "character" and (e.force.name ~= "neutral" or e.type == "corpse"
                or e.type == "item-entity" or e.type == "fire" or e.name:find("demolisher%-corpse")) then
            e.destroy()
        end
    end
    for _, e in pairs(surface.find_entities_filtered { position = c, radius = 60, force = "enemy" }) do e.destroy() end
end

-- put(name, dx, dy, dir): build for `force` at c + (dx, dy), only on open ground.
function scene.builder(surface, c, force)
    return function(name, x, y, dir)
        local p = { c.x + x, c.y + y }
        if not prototypes.entity[name] or not host.is_open(surface, p[1], p[2]) then return nil end
        return surface.create_entity { name = name, position = p, force = force, direction = dir, raise_built = true }
    end
end

function scene.power(put, x, y)
    local eei = put("electric-energy-interface", x, y)
    if eei then eei.power_production = 1e8; eei.electric_buffer_size = 1e8 end
    return eei
end

function scene.belt(put, x, y0, y1)
    for y = y0, y1 do
        local b = put("transport-belt", x, y + 0.5, defines.direction.south)
        if b then
            b.get_transport_line(1).insert_at_back({ name = "iron-plate", count = 1 })
            b.get_transport_line(2).insert_at_back({ name = "copper-plate", count = 1 })
        end
    end
end

function scene.assembler(put, x, y)
    local a = put("assembling-machine-2", x, y)
    if a then a.set_recipe("iron-gear-wheel"); a.insert({ name = "iron-plate", count = 100 }) end
    return a
end

function scene.furnace(put, x, y)
    local f = put("stone-furnace", x, y)
    if f then f.insert({ name = "coal", count = 20 }); f.insert({ name = "iron-ore", count = 40 }) end
    return f
end

function scene.turrets(put, spots, ammo, n)
    local out = {}
    for _, s in pairs(spots) do
        local t = put("gun-turret", s[1], s[2])
        if t then t.insert({ name = ammo, count = n or 100 }); out[#out + 1] = t end
    end
    return out
end

function scene.wall_column(put, x, y0, y1)
    for y = y0, y1 do put("stone-wall", x + 0.5, y + 0.5) end
end

-- A working little base: power, a belt with plates, assemblers, furnaces, poles.
function scene.base(put, ox, oy)
    scene.power(put, ox - 9, oy + 7)
    for _, p in pairs({ { -7, 5 }, { -3, 2 }, { 2, 2 }, { 6, 2 }, { -3, -3 }, { 2, -3 } }) do put("small-electric-pole", ox + p[1], oy + p[2]) end
    scene.belt(put, ox - 5.5, oy - 6, oy + 6)
    for _, x in pairs({ -2.5, 0.5, 3.5 }) do scene.assembler(put, ox + x, oy + 0.5) end
    for k = 0, 2 do scene.furnace(put, ox - 1 + k * 2.5, oy + 4) end
end

-- Walls and gates in the scene: how many, and how many are hurt.
function scene.walls(surface, c, hw, hh)
    local n, hurt = 0, 0
    for _, w in pairs(surface.find_entities_filtered { area = scene.area(c, hw, hh), type = { "wall", "gate" } }) do
        n = n + 1
        if w.health < w.max_health then hurt = hurt + 1 end
    end
    return n, hurt
end

function scene.buildings(surface, c, hw, hh)
    return surface.count_entities_filtered { area = scene.area(c, hw, hh), force = "player",
        type = { "assembling-machine", "furnace", "transport-belt", "ammo-turret", "electric-pole" } }
end

function scene.blocking(surface, c, hw, hh)
    local names = host.blocking_names()
    if #names == 0 then return 0 end
    return surface.count_entities_filtered { area = scene.area(c, hw, hh), name = names }
end

-- Walk from c in direction (dx, dy) to the last open point before closed
-- land (at most `max` tiles: in open country, that far out).
function scene.edge(surface, c, dx, dy, max)
    local last
    for d = 0, max or 30, 0.5 do
        local p = { x = c.x + dx * d, y = c.y + dy * d }
        if not host.is_open(surface, p.x, p.y) then break end
        last = p
    end
    return last
end

-- Stand-still units for stills (cease-fire with the player's force).
function scene.lineup(surface, c, list, force)
    local out = {}
    for _, e in pairs(list) do
        if prototypes.entity[e[1]] then
            local p = surface.find_non_colliding_position(e[1], { c.x + e[2], c.y + e[3] }, 4, 0.25) or { c.x + e[2], c.y + e[3] }
            local u = surface.create_entity { name = e[1], position = p, force = "enemy", direction = defines.direction.south }
            if u and u.commandable then
                u.commandable.set_command { type = defines.command.stop, distraction = defines.distraction.none, ticks_to_wait = 60 * 600 }
            end
            if u then out[#out + 1] = { name = e[1], x = u.position.x, y = u.position.y } end
        end
    end
    game.forces.enemy.set_cease_fire(force, true)
    return out
end

-- Open-country default centre: open land near the player, clear of liquid.
function scene.spot(player, hw, hh)
    local surface = player.surface
    local p0 = player.position
    for r = 0, 120, 8 do
        for k = 0, 7 do
            local a = k / 8 * 2 * math.pi
            local c = { x = math.floor(p0.x + math.cos(a) * r), y = math.floor(p0.y + math.sin(a) * r) }
            if scene.room(surface, c, hw, hh) then return c end
            if r == 0 then break end
        end
    end
    return { x = math.floor(p0.x), y = math.floor(p0.y) }
end

-- Is the rectangle open land with no liquid? (sampled every 4 tiles)
function scene.room(surface, c, hw, hh)
    for dx = -hw, hw, 4 do
        for dy = -hh, hh, 4 do
            if not host.is_open(surface, c.x + dx, c.y + dy) then return false end
        end
    end
    return surface.count_tiles_filtered { area = scene.area(c, hw, hh), collision_mask = "water_tile", limit = 1 } == 0
end

-- Film mode: ALT on, GUI hidden, console cleared.
function scene.cinema(player, zoom)
    local s = player.game_view_settings
    s.show_entity_info = true
    for _, k in pairs({ "show_controller_gui", "show_minimap", "show_research_info", "show_side_menu", "show_quickbar",
        "show_shortcut_bar", "show_alert_gui", "show_crafting_queue", "show_tool_bar", "show_hotkey_suggestions",
        "show_entity_tooltip", "show_pins_gui", "show_surface_list", "update_entity_selection" }) do
        s[k] = false
    end
    player.clear_console()
    if zoom then player.zoom = zoom end
end

return scene
