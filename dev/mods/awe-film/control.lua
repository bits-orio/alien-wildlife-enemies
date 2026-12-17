-- AWE filming mod (dev/rig.sh). Remote interface "awe-film":
--   prep(region, daytime)         land on the planet, build the base, calm creatures, camera
--   go()                          start the timeline (calm -> mad at MAD_S -> boss at BOSS_S)
--   still(region, kind, daytime, zoom, file)   kind: calm | mad  (needs prep first)
--   report()                      log AWE_FILM lines (turrets, buildings, enemies)
-- Creature names per region: {calm name, mad name, dx, dy} relative to the base centre.
local CAST = {
    vulcanus = { { "awe-cinder-mite-calm", "awe-cinder-mite", -8, 7 }, { "awe-cinder-mite-calm", "awe-cinder-mite", -5, 9 },
        { "awe-cinder-mite-calm", "awe-cinder-mite", -3, 6 }, { "awe-emberwing-calm", "awe-emberwing", 1, 7 },
        { "awe-emberwing-calm", "awe-emberwing", 5, 9 } },
    gleba = { { "awe-gleba-skitterer", "awe-gleba-skitterer-mad", -8, 7 }, { "awe-gleba-skitterer", "awe-gleba-skitterer-mad", -5, 9 },
        { "awe-gleba-bloatfly-calm", "awe-gleba-bloatfly", -1, 7 }, { "awe-gleba-bloatfly-calm", "awe-gleba-bloatfly", 3, 9 } },
    fulgora = { { "awe-scrap-skitter-calm", "awe-scrap-skitter", -8, 7 }, { "awe-scrap-skitter-calm", "awe-scrap-skitter", -5, 9 },
        { "awe-arc-wraith-calm", "awe-arc-wraith", -1, 7 }, { "awe-arc-wraith-calm", "awe-arc-wraith", 3, 9 } },
    aquilo = { { "awe-rime-crawler-calm", "awe-rime-crawler", -8, 7 }, { "awe-rime-crawler-calm", "awe-rime-crawler", -5, 9 },
        { "awe-shard-harrier-calm", "awe-shard-harrier", -1, 7 }, { "awe-shard-harrier-calm", "awe-shard-harrier", 3, 9 } },
}
-- the calm boss stood still for stills (vulcanus has none: its wyrm crosses)
local STILL_BOSS = {
    gleba = { "awe-gleba-stalker-2", "awe-gleba-stalker-2-mad", 9, 8 },
    fulgora = { "awe-scrap-mimic-calm", "awe-scrap-mimic", 9, 8 },
    aquilo = { "awe-glacier-hulk-calm-2", "awe-glacier-hulk-2", 9, 8 },
}
local MAD_S, BOSS_S = 7, 17

script.on_init(function()
    local fp = remote.interfaces.freeplay
    if fp and fp.set_skip_intro then remote.call("freeplay", "set_skip_intro", true) end
    if fp and fp.set_disable_crashsite then remote.call("freeplay", "set_disable_crashsite", true) end
    storage.film = {}
end)

script.on_event(defines.events.on_tick, function(e)
    if e.tick == 1 then log("HARNESS_READY tick " .. e.tick) end
    if e.tick % 300 == 0 and storage.film and storage.film.tower and storage.film.tower.valid then
        storage.film.tower.insert({ name = "solid-fuel", count = 40 })   -- Aquilo's heating tower must not run dry
    end
    local f = storage.film
    if not (f and f.t0) then return end
    local p = game.players[1]
    local t = e.tick - f.t0
    if t < 0 then return end
    local s = game.get_surface(f.si)
    -- slow pan
    local k = math.min(1, t / (60 * 34))
    p.teleport({ f.c.x + 1 + f.pan * k, f.c.y + 2.5 }, s)
    if t == 0 then p.clear_console(); log("AWE_FILM go tick " .. e.tick) end
    if t == MAD_S * 60 then
        f.mad = true
        for _, u in pairs(s.find_entities_filtered { position = f.c, radius = 40, force = "enemy" }) do
            local twin = f.twin[u.name]
            if twin then
                local pos, o = u.position, u.orientation
                u.destroy()
                local m = s.create_entity { name = twin, position = pos, force = "enemy" }
                if m then f.units[#f.units + 1] = m end
            end
        end
        game.forces.enemy.set_cease_fire(game.forces.player, false)
        game.forces.player.set_cease_fire(game.forces.enemy, false)
        for _, m in pairs(f.units) do
            if m.valid and m.commandable then
                m.commandable.set_command { type = defines.command.attack_area, destination = { f.c.x + 2, f.c.y - 3 }, radius = 14,
                    distraction = defines.distraction.by_anything }
            end
        end
        local wn = remote.call("awe", "wave", f.region, f.si, f.c.x - 24, f.c.y + 6, 5)
        local fn = remote.call("awe", "flyer", f.region, f.si, f.c.x - 22, f.c.y + 2, 3)
        log("AWE_FILM extra wave " .. tostring(wn) .. " flyers " .. tostring(fn))
        log("AWE_FILM mad tick " .. e.tick .. " units " .. #f.units)
    end
    if t == BOSS_S * 60 then
        local ok
        if f.region == "fulgora" then
            -- awe.boss leaves the mimic dormant (an ambush turret with a 4.5-tile range) until something walks
            -- within reach, so the film wakes one beside the west turret through awe-dev
            ok = remote.call("awe-dev", "fulgora_spawn", f.si, "mimic", f.c.x - 8, f.c.y + 5, 1)
        else
            ok = remote.call("awe", "boss", f.region, f.si, f.c.x - 4, f.c.y + 4, 2)
        end
        log("AWE_FILM boss tick " .. e.tick .. " started=" .. tostring(ok))
    end
    if t == 36 * 60 then f.t0 = nil end
end)

local function land(surface, x, y, hw, hh)
    local area = { { x - hw, y - hh }, { x + hw, y + hh } }
    local wet = surface.planet and surface.planet.name == "aquilo"
    if wet then   -- Aquilo: brash ice also carries the water_tile layer; only the ocean counts
        return surface.count_tiles_filtered { area = area, name = { "ammoniacal-ocean", "ammoniacal-ocean-2" }, limit = 1 } == 0
            and surface.count_entities_filtered { area = area, type = "cliff", limit = 1 } == 0
    end
    return surface.count_tiles_filtered { area = area, collision_mask = "water_tile", limit = 1 } == 0
        and surface.count_entities_filtered { area = area, type = "cliff", limit = 1 } == 0
end

local function find(surface, hw, hh)
    for r = 0, 200, 8 do
        for k = 0, math.max(0, r - 1) do
            local a = k / math.max(1, r) * 2 * math.pi
            local x, y = math.floor(math.cos(a) * r), math.floor(math.sin(a) * r)
            if land(surface, x, y, hw, hh) then return { x = x, y = y } end
        end
    end
end

local function build(surface, c, region)
    local function put(name, x, y, dir, extra)
        local t = { name = name, position = { c.x + x, c.y + y }, force = "player", direction = dir, raise_built = true }
        for kk, v in pairs(extra or {}) do t[kk] = v end
        return surface.create_entity(t)
    end
    local eei = put("electric-energy-interface", -10.5, -4)
    if eei then eei.power_production = 1e8; eei.electric_buffer_size = 1e8 end
    local aq = region == "aquilo"
    if aq then   -- Aquilo: everything freezes without heat: a heating tower, heat pipes along the belt line, medium poles in the gaps
        put("small-electric-pole", -8.5, -4.5); put("medium-electric-pole", -3.5, -4.5); put("medium-electric-pole", 0.5, -4.5); put("medium-electric-pole", 4.5, -4.5)
        local t = put("heating-tower", -13.5, -0.5)
        if t then t.insert({ name = "solid-fuel", count = 100 }); storage.film_tower = t end
        for x = -11.5, 10.5 do put("heat-pipe", x, -2.5); put("heat-pipe", x, 0.5) end
        put("heat-pipe", -11.5, -1.5); put("heat-pipe", -11.5, -0.5)
    end
    for _, p in pairs(aq and {} or { { -8.5, -2.5 }, { -3.5, -2.5 }, { 0.5, -2.5 }, { 4.5, -2.5 }, { 8, -2.5 }, { 11, -2.5 }, { 10, 3.5 }, { -4, 2.5 }, { 4, 2.5 } }) do
        put("small-electric-pole", p[1], p[2])
    end
    for x = -8, 9 do
        local b = put("transport-belt", x + 0.5, -0.5, defines.direction.east)
        if b then
            b.get_transport_line(1).insert_at_back({ name = "iron-plate", count = 1 })
            b.get_transport_line(2).insert_at_back({ name = "copper-plate", count = 1 })
        end
    end
    for _, x in pairs({ -5.5, -1.5, 2.5 }) do
        local a = put("assembling-machine-2", x, -4.5)
        if a then a.set_recipe("iron-gear-wheel"); a.insert({ name = "iron-plate", count = 100 }) end
        put("inserter", x, -1.5, defines.direction.north)
    end
    for _, x in pairs({ 6, 8.5 }) do
        local f = put("stone-furnace", x, -4)
        if f then f.insert({ name = "coal", count = 20 }); f.insert({ name = "iron-ore", count = 40 }) end
        put("inserter", x - 0.5, -1.5, defines.direction.north)
    end
    for dy = -3, 4 do put("stone-wall", 14.5, dy + 0.5) end
    local turrets = {}
    for _, p in pairs(aq and { { -6, 2 }, { 2, 2 }, { 12, 1 }, { 12, 4 } } or { { -6, 3.5 }, { 3, 3.5 }, { 11.5, 0.5 }, { 11.5, 4.5 } }) do
        local t = put("gun-turret", p[1], p[2])
        if t then t.insert({ name = "piercing-rounds-magazine", count = 60 }); turrets[#turrets + 1] = t end
    end
    return turrets
end

local function clear(surface, c)
    for _, e in pairs(surface.find_entities_filtered { position = c, radius = 80, force = { "enemy", "player" } }) do
        if e.valid and e.type ~= "character" then e.destroy() end
    end
    for _, e in pairs(surface.find_entities_filtered { position = c, radius = 80, type = { "corpse", "item-entity", "fire" } }) do e.destroy() end
    for _, e in pairs(surface.find_entities_filtered { area = { { c.x - 30, c.y - 18 }, { c.x + 30, c.y + 20 } }, type = { "tree", "plant", "fish", "simple-entity", "simple-entity-with-owner" } }) do e.destroy() end
end

local function spawn_calm(surface, c, region, with_boss)
    local list = {}
    for _, e in pairs(CAST[region]) do list[#list + 1] = e end
    if with_boss and STILL_BOSS[region] then list[#list + 1] = STILL_BOSS[region] end
    local twin = {}
    for _, e in pairs(list) do
        twin[e[1]] = e[2]
        if not prototypes.entity[e[1]] then log("AWE_FILM MISSING " .. e[1]) end
        if not prototypes.entity[e[2]] then log("AWE_FILM MISSING " .. e[2]) end
        local pos = surface.find_non_colliding_position(e[1], { c.x + e[3], c.y + e[4] }, 3, 0.25) or { c.x + e[3], c.y + e[4] }
        local u = surface.create_entity { name = e[1], position = pos, force = "enemy", direction = defines.direction.south }
        if u and u.commandable then
            u.commandable.set_command { type = defines.command.stop, distraction = defines.distraction.none, ticks_to_wait = 60 * 600 }
        end
    end
    return twin
end

local I = {}

function I.prep(region, daytime, zoom)
    local p = game.players[1]
    local planet = game.planets[region]
    local surface = planet.surface or planet.create_surface()
    surface.request_to_generate_chunks({ 0, 0 }, 6)
    surface.force_generate_chunk_requests()
    surface.freeze_daytime = true
    surface.daytime = daytime or 0
    local c = find(surface, 22, 14) or find(surface, 18, 11) or find(surface, 16, 10)
    if not c then log("AWE_FILM no land on " .. region); return false end
    remote.call("awe-dev", "stop_all")
    clear(surface, c)
    game.forces.enemy.set_cease_fire(game.forces.player, true)
    game.forces.player.set_cease_fire(game.forces.enemy, true)
    local turrets = build(surface, c, region)
    local twin = spawn_calm(surface, c, region, false)
    storage.film = { region = region, si = surface.index, c = c, twin = twin, units = {}, turrets = turrets, pan = 0, tower = storage.film_tower }
    storage.film_tower = nil
    if p.character then p.character.destructible = false end
    p.teleport({ c.x + 1, c.y + 2 }, surface)
    p.set_controller { type = defines.controllers.spectator }
    p.teleport({ c.x + 1, c.y + 2 }, surface)
    for _, ch in pairs(surface.find_entities_filtered { type = "character" }) do ch.teleport({ c.x + 300, c.y }) end
    remote.call("awe-dev", "cinema", p.index, zoom or 1.2)
    log("AWE_FILM prep " .. region .. " at " .. c.x .. "," .. c.y .. " turrets " .. #turrets)
    return c
end

function I.go(pan)
    local f = storage.film
    f.t0 = game.tick + 60 * 6   -- 6 s lead to the timeline: the recording starts inside it
    f.pan = pan or 3
    f.units = {}
end

-- A still of the prepared scene: kind "calm" (cast + the calm boss) or "mad"
function I.still(kind, daytime, zoom, file, boss)
    local f = storage.film
    local s = game.get_surface(f.si)
    local c = f.c
    remote.call("awe-dev", "stop_all")   -- stop the wyrm's crossing before its entities are cleared away
    clear(s, c)
    f.turrets = build(s, c, f.region)
    f.tower = storage.film_tower; storage.film_tower = nil
    game.forces.enemy.set_cease_fire(game.forces.player, true)
    game.forces.player.set_cease_fire(game.forces.enemy, true)
    if kind == "calm" then
        spawn_calm(s, c, f.region, true)
        if f.region == "vulcanus" then remote.call("awe", "boss", f.region, f.si, c.x + 6, c.y + 6, 2) end
    else
        for _, e in pairs({ CAST[f.region][1], CAST[f.region][3], STILL_BOSS[f.region] or CAST[f.region][4] }) do
            local pos = { c.x + e[3] / 2, c.y + 5 + (e[4] - 7) / 2 }
            local u = s.create_entity { name = e[2], position = s.find_non_colliding_position(e[2], pos, 3, 0.25) or pos, force = "enemy" }
            if u and u.commandable then
                u.commandable.set_command { type = defines.command.stop, distraction = defines.distraction.none, ticks_to_wait = 60 * 600 }
            end
        end
    end
    f.still = { file = file, kind = kind, daytime = daytime, zoom = zoom }
end

function I.shoot(daytime, zoom, file, dx, dy, w, h)
    local f = storage.film
    local s = game.get_surface(f.si)
    s.daytime = daytime
    game.take_screenshot { player = game.players[1], surface = s, position = { f.c.x + (dx or 0), f.c.y + (dy or 2) },
        resolution = { w or 1920, h or 1080 }, zoom = zoom, path = file, hide_clouds = true, hide_fog = true, force_render = true,
        show_entity_info = true, daytime = daytime, anti_alias = false }
    log("AWE_FILM shot " .. file)
end

function I.report()
    local f = storage.film
    local s = game.get_surface(f.si)
    local en = s.count_entities_filtered { position = f.c, radius = 60, force = "enemy" }
    local bld = s.count_entities_filtered { position = f.c, radius = 40, force = "player", type = { "assembling-machine", "furnace", "transport-belt", "inserter", "electric-pole", "wall", "ammo-turret" } }
    local tur, ammo = 0, 0
    for _, t in pairs(s.find_entities_filtered { position = f.c, radius = 40, name = "gun-turret" }) do
        tur = tur + 1
        ammo = ammo + (t.get_inventory(defines.inventory.turret_ammo).get_item_count())
    end
    log("AWE_FILM report tick " .. game.tick .. " enemies " .. en .. " buildings " .. bld .. " turrets " .. tur .. " ammo " .. ammo ..
        " kills " .. tostring(game.forces.player.get_kill_count_statistics and "stat" or ""))
    return en
end

remote.add_interface("awe-film", I)
