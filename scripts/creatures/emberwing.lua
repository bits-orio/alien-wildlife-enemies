-- Emberwing flights, the Vulcanus flyer.
--
-- A flight: a vent over the target glows and rains ash (where the host lets
-- flyers come down: a cave's ceiling, the open sky), then the
-- emberwings drop out of the dark (calm: deep-red wings, a slow glide),
-- circle a moment, flare up (aggressive twin, shriek) and hunt over walls,
-- rock and pillars (no collision layers), spitting magma at what the player
-- built. Turrets shoot them down. When the fight is over they dull and climb
-- back up into the dark. They never stray: an emberwing that drifts over
-- closed land or void, or too far from its vent, is called back.
--
-- Called from scripts/creatures/cinder.lua (cinder.flyer and its keyed tick); the
-- same CPU rules: nothing while none are out, one budgeted step per 30 ticks.
local lib = require("scripts.creatures.cinder_lib")
local hash = require("scripts.lib.hash")

local host = lib.host
local ember = {}

ember.UNIT, ember.CALM = "awe-emberwing", "awe-emberwing-calm"
local MAX_FLIGHT = 12
local MAX_OUT = 30
local DROP_PER_STEP = 3
local WARN_TICKS = 60
local CIRCLE_TICKS = 90
local FIGHT_TICKS = 60 * 35
local LEASH = 22             -- tiles from the vent before it is called back
local IDLE_STEPS = 4
local S_PICK = 9321

function ember.ready() return prototypes.entity[ember.UNIT] ~= nil end

-- Open floor spots around `p` (flyers come down over open ground only).
local function drop_spots(surface, p, r)
    local out = {}
    local is_open = host.open_memo(surface)
    for dx = -r, r do
        for dy = -r, r do
            if dx * dx + dy * dy <= r * r and is_open(p.x + dx, p.y + dy)
                and not host.sealed(surface, p.x + dx, p.y + dy, "land") then
                out[#out + 1] = { x = math.floor(p.x + dx) + 0.5, y = math.floor(p.y + dy) + 0.5 }
            end
        end
    end
    return out
end

local function out_on(surface)
    local n = 0
    for _, f in pairs(lib.st().flights) do
        if f.surface == surface then n = n + #f.units + f.pending end
    end
    return n
end

-- opts: vent (position), circle_ticks, fight_ticks
function ember.flight(surface, pos, size, opts)
    opts = opts or {}
    if not ember.ready() then return 0 end
    size = math.min(MAX_FLIGHT, math.max(0, math.floor(size or 4)), MAX_OUT - out_on(surface))
    if size <= 0 then return 0 end
    -- the vent: where the host lets flyers come down, a few tiles from the target
    local vent = opts.vent or host.emerge_point(surface, pos, "ceiling", 2, 6)
    if not vent then return 0 end
    local spots = drop_spots(surface, vent, 2)
    if #spots == 0 then return 0 end
    local id = lib.new_id()
    local f = {
        id = id, surface = surface, target = { x = pos.x, y = pos.y }, vent = vent, spots = spots,
        pending = size, units = {}, phase = "warn", cursor = 1, idle = 0,
        drop_at = game.tick + WARN_TICKS, circle_ticks = opts.circle_ticks or CIRCLE_TICKS,
        fight_ticks = opts.fight_ticks or FIGHT_TICKS,
        seed = (surface.map_gen_settings.seed + id * 104729) % 2147483647,
    }
    lib.st().flights[id] = f
    if lib.watched(surface, vent) then
        rendering.draw_animation { animation = "awe-emberwing-vent-glow", target = vent, surface = surface,
            render_layer = "lower-object-above-shadow", animation_speed = 0.25, time_to_live = WARN_TICKS + 90 }
        lib.sound(surface, "awe-emberwing-idle", vent)
    end
    if ember.wake then ember.wake() end
    log("AWE emberwing flight #" .. id .. " of " .. size .. " at " .. math.floor(vent.x) .. "," .. math.floor(vent.y))
    return size
end

-- Spit at what the host says is worth hitting near it (walls never).
local function command_attack(f, u)
    local t = lib.pick_target(f, u)
    if t then
        u.commandable.set_command { type = defines.command.attack, target = t, distraction = defines.distraction.by_enemy }
        return true
    end
    return false
end

local function drop(f, tick)
    local surface = f.surface
    local watched = lib.watched(surface, f.vent)
    for k = 1, math.min(DROP_PER_STEP, f.pending) do
        local i = math.floor(hash.roll(f.seed, f.pending, tick + k, S_PICK) * #f.spots) + 1
        local p = f.spots[i]
        f.pending = f.pending - 1
        local u = surface.create_entity { name = ember.CALM, position = p, force = "enemy" }
        if u then
            f.units[#f.units + 1] = u
            if watched then lib.fx(surface, "awe-emberwing-vent", p) end
            -- a lazy circle around the vent before they flare up
            u.commandable.set_command { type = defines.command.go_to_location, radius = 1,
                destination = { x = f.vent.x + 3 * math.cos(i), y = f.vent.y + 3 * math.sin(i) }, distraction = defines.distraction.none }
        end
    end
end

-- Over open ground and on its leash? Otherwise send it back toward the vent.
local function leash(f, u)
    local p = u.position
    local far = (p.x - f.vent.x) ^ 2 + (p.y - f.vent.y) ^ 2 > LEASH * LEASH
    f.open = f.open or {}   -- tile answers for this flight's life (storage: the same on every peer)
    if far or not host.open_cached(f.open, f.surface, p.x, p.y) then
        f.strays = f.strays or {}
        local n = (f.strays[u.unit_number] or 0) + 1
        f.strays[u.unit_number] = n
        if far or n >= 3 then
            f.strays[u.unit_number] = nil
            u.commandable.set_command { type = defines.command.go_to_location, destination = f.vent, radius = 3,
                distraction = defines.distraction.none }
            return true
        end
    elseif f.strays then
        f.strays[u.unit_number] = nil
    end
    return false
end

local function leave(f, tick)
    if f.phase == "leave" then return end
    f.phase = "leave"
    f.pending = 0
    f.cursor = 1
    f.leave_at = {}
end

local function step(f, tick)
    if f.phase == "warn" then
        if tick >= f.drop_at then f.phase = "drop" end
        return
    end
    if f.phase == "drop" then
        drop(f, tick)
        if f.pending <= 0 then
            f.phase = "circle"
            f.rouse_at = tick + f.circle_ticks
        end
    elseif f.phase == "circle" and tick >= f.rouse_at then
        f.phase = "fight"
        f.fight_until = tick + f.fight_ticks
        f.cursor = 1
        lib.sound(f.surface, "awe-emberwing-aggro", f.vent)
    end
    local n = lib.compact(f)
    if f.phase == "fight" then
        if tick >= f.fight_until then
            leave(f, tick)
        else
            local busy = false
            lib.each_budget(f, function(u)
                if u.name == ember.CALM then
                    local m = lib.swap(u, ember.UNIT)
                    if m then command_attack(f, m) end
                    busy = true
                    return m or false
                end
                if leash(f, u) then
                    busy = true
                elseif lib.busy(u) then
                    busy = true
                elseif command_attack(f, u) then
                    busy = true
                end
            end)
            f.idle = busy and 0 or (f.idle + 1)
            if f.idle >= IDLE_STEPS then leave(f, tick) end
        end
    end
    if f.phase == "leave" then
        local watched = lib.watched(f.surface, f.vent)
        lib.each_budget(f, function(u)
            if u.name == ember.UNIT then
                u = lib.swap(u, ember.CALM)
                if not u then return false end
                f.leave_at[u.unit_number] = tick + 30 + (u.unit_number % 4) * 30
                u.commandable.set_command { type = defines.command.go_to_location, destination = f.vent, radius = 2,
                    distraction = defines.distraction.none }
                return u
            end
            local at = f.leave_at[u.unit_number]
            if not at then
                f.leave_at[u.unit_number] = tick + 30
            elseif tick >= at then
                -- up into the ceiling dark
                if watched then lib.fx(f.surface, "awe-emberwing-vent", u.position) end
                f.leave_at[u.unit_number] = nil
                u.destroy()
                return false
            end
            return u
        end)
        n = lib.compact(f)
    end
    if n == 0 and f.pending <= 0 and f.phase ~= "warn" and f.phase ~= "drop" then
        log("AWE emberwing flight #" .. f.id .. " over (" .. f.phase .. ")")
        lib.st().flights[f.id] = nil
    end
end

function ember.step(tick)
    local s = storage.cinder
    if not (s and next(s.flights)) then return end
    for id, f in pairs(s.flights) do
        if not f.surface.valid then s.flights[id] = nil else step(f, tick) end
    end
end

function ember.count(surface_index)
    local n = 0
    for _, f in pairs(lib.st().flights) do
        if not surface_index or f.surface.index == surface_index then n = n + #f.units + f.pending end
    end
    return n
end

function ember.stop_all()
    local s = lib.st()
    for id, f in pairs(s.flights) do
        for _, u in pairs(f.units) do if u.valid then u.destroy() end end
        s.flights[id] = nil
    end
end

return ember
