-- Helpers shared by the Vulcanus wave (scripts/creatures/cinder.lua) and
-- flyer (scripts/creatures/emberwing.lua) summoners. The host is reached
-- only through scripts/host.lua.
local host = require("scripts.host")

local lib = {}
lib.host = host

lib.STEP = 30          -- ticks between steps while anything is out
lib.BUDGET = 12        -- units looked at per group per step (round robin)
local WATCH_R2 = 48 * 48

function lib.st()
    storage.cinder = storage.cinder or { next_id = 1, waves = {}, flights = {} }
    return storage.cinder
end

function lib.new_id()
    local s = lib.st()
    local id = s.next_id
    s.next_id = id + 1
    return id
end

-- Is a connected player within about a screen of `pos`? (visual effects only)
function lib.watched(surface, pos)
    for _, p in pairs(game.connected_players) do
        if p.surface == surface then
            local q = p.position
            if (q.x - pos.x) ^ 2 + (q.y - pos.y) ^ 2 < WATCH_R2 then return true end
        end
    end
    return false
end

function lib.sound(surface, path, pos)
    if helpers.is_valid_sound_path(path) then
        surface.play_sound { path = path, position = pos }
    end
end

function lib.fx(surface, name, pos)
    surface.create_entity { name = name, position = pos }
end

-- Replace a unit with its calm/aggressive twin in place (same health).
function lib.swap(u, name)
    if u.name == name then return u end
    local surface, pos, hp, ori = u.surface, u.position, u.health, u.orientation
    local max_old = u.max_health
    u.destroy()
    local n = surface.create_entity { name = name, position = pos, force = "enemy" }
    if n then
        n.health = n.max_health * hp / max_old
        n.orientation = ori
    end
    return n
end

-- Visit up to BUDGET live units of a group, starting where the last step stopped.
function lib.each_budget(g, fn)
    local n = #g.units
    if n == 0 then return end
    local i = g.cursor or 1
    for _ = 1, math.min(lib.BUDGET, n) do
        if i > n then i = 1 end
        local u = g.units[i]
        if u and u.valid then
            local r = fn(u, i)
            if r ~= nil then g.units[i] = r or nil end
        end
        i = i + 1
    end
    g.cursor = i
end

function lib.compact(g)
    local live = {}
    for _, u in pairs(g.units) do
        if u and u.valid then live[#live + 1] = u end
    end
    g.units = live
    if (g.cursor or 1) > #live then g.cursor = 1 end
    return #live
end

-- What a unit should go for: the host's pick near the unit, else near the
-- group's target point (walls, gates and supports are never picked).
function lib.pick_target(g, u)
    return host.pick_target(u.surface, u.position, 12, "enemy")
        or host.pick_target(u.surface, g.target, 18, "enemy")
end

-- Busy = attacking, on a detour or walking somewhere. A unit whose command
-- finished falls back to wandering; that counts as idle.
function lib.busy(u)
    local c = u.commandable.command
    if not c then return false end
    local t = c.type
    return t == defines.command.attack or t == defines.command.compound or t == defines.command.go_to_location
        or t == defines.command.attack_area
end

-- A walker that has not moved for two steps while its target is still out of
-- reach is gnawing at something in its way (a wall line, perhaps one the
-- host made immune).
-- Send it on a detour along the obstacle (alternating sides, wider each
-- time), then at its target again. Fixed work per stuck unit.
function lib.unstick(g, u, reach)
    g.last = g.last or {}
    local key = u.unit_number
    local c = u.commandable.command
    local t = c and (c.target or (c.commands and c.commands[#c.commands] and c.commands[#c.commands].target))
    local p = u.position
    local rec = g.last[key]
    if not (t and t.valid) then g.last[key] = nil return false end
    local tp = t.position
    local far = (tp.x - p.x) ^ 2 + (tp.y - p.y) ^ 2 > (reach or 3) ^ 2
    if rec and far and (rec.x - p.x) ^ 2 + (rec.y - p.y) ^ 2 < 0.09 then
        rec.n = rec.n + 1
    else
        g.last[key] = { x = p.x, y = p.y, n = 0, tries = rec and rec.tries or 0 }
        return false
    end
    if rec.n < 2 then return false end
    rec.n = 0
    rec.tries = rec.tries + 1
    local dx, dy = tp.x - p.x, tp.y - p.y
    local l = math.sqrt(dx * dx + dy * dy)
    local nx, ny = -dy / l, dx / l
    local side = (rec.tries % 2 == 0) and 1 or -1
    local k = 3 + 3 * math.floor((rec.tries + 1) / 2)
    local wp = { x = p.x + nx * k * side - dx / l, y = p.y + ny * k * side - dy / l }
    if not host.is_open(u.surface, wp.x, wp.y) then
        wp = { x = p.x - nx * k * side - dx / l, y = p.y - ny * k * side - dy / l }
    end
    u.commandable.set_command { type = defines.command.compound, structure_type = defines.compound_command.return_last, commands = {
        { type = defines.command.go_to_location, destination = wp, radius = 1.5, distraction = defines.distraction.none },
        { type = defines.command.attack, target = t, distraction = defines.distraction.by_enemy },
    } }
    return true
end

function lib.count_units(list_)
    local n = 0
    for _, g in pairs(list_) do n = n + #g.units + (g.pending or 0) end
    return n
end

return lib
