-- Test sites: open land on a planet surface (created by the test), with a
-- little factory the wildlife can go for.
local sites = {}

local REGIONS = { "vulcanus", "gleba", "fulgora", "aquilo" }
sites.REGIONS = REGIONS

-- Land a factory can stand on: no liquid, void or cliff in the box.
local function land(surface, x, y, hw, hh)
    local area = { { x - hw, y - hh }, { x + hw, y + hh } }
    return surface.count_tiles_filtered { area = area, collision_mask = { "water_tile", "player" }, limit = 1 } == 0
        and surface.count_entities_filtered { area = area, type = { "cliff", "simple-entity" }, limit = 1 } == 0
end

function sites.find(surface, x0, y0, hw, hh)
    for r = 0, 160, 8 do
        for k = 0, math.max(0, r - 1) do
            local a = k / math.max(1, r) * 2 * math.pi
            local x, y = math.floor(x0 + math.cos(a) * r), math.floor(y0 + math.sin(a) * r)
            if land(surface, x, y, hw, hh) then return { x = x, y = y } end
        end
    end
end

local function put(surface, name, x, y, extra)
    local t = { name = name, position = { x, y }, force = "player" }
    for k, v in pairs(extra or {}) do t[k] = v end
    if not surface.can_place_entity(t) then return nil end
    return surface.create_entity(t)
end

-- A working little factory around c, with a gun turret and a wall line.
function sites.factory(surface, c)
    local eei = put(surface, "electric-energy-interface", c.x - 8, c.y + 4)
    if eei then eei.power_production = 1e8; eei.electric_buffer_size = 1e8 end
    put(surface, "small-electric-pole", c.x - 6, c.y + 2)
    put(surface, "small-electric-pole", c.x - 1, c.y + 2)
    put(surface, "small-electric-pole", c.x + 4, c.y + 2)
    for _, x in pairs({ -4.5, -0.5, 3.5 }) do
        local a = put(surface, "assembling-machine-2", c.x + x, c.y - 0.5)
        if a then a.set_recipe("iron-gear-wheel"); a.insert({ name = "iron-plate", count = 100 }) end
    end
    for y = -5, 5 do put(surface, "transport-belt", c.x + 7.5, c.y + y + 0.5, { direction = defines.direction.south }) end
    for y = -5, 5 do put(surface, "stone-wall", c.x - 11.5, c.y + y + 0.5) end
    local t = put(surface, "gun-turret", c.x + 1, c.y + 5)
    if t then t.insert({ name = "piercing-rounds-magazine", count = 50 }) end
end

-- Planet surfaces with a factory each; returns { region = {si, x, y} }.
function sites.setup()
    local out = {}
    for _, r in pairs(REGIONS) do
        local planet = game.planets[r]
        local surface = planet.surface or planet.create_surface()
        surface.request_to_generate_chunks({ 0, 0 }, 5)
        surface.force_generate_chunk_requests()
        surface.always_day = true
        local c = sites.find(surface, 0, 0, 14, 8) or sites.find(surface, 0, 0, 9, 6)
        if not c then
            local names = {}
            for _, t in pairs(surface.find_tiles_filtered { area = { { -80, -80 }, { 80, 80 } } }) do names[t.name] = (names[t.name] or 0) + 1 end
            log("AWE sites: no land on " .. r .. ": " .. serpent.line(names))
        end
        if c then
            sites.factory(surface, c)
            out[r] = { si = surface.index, x = c.x, y = c.y }
        end
    end
    return out
end

return sites
