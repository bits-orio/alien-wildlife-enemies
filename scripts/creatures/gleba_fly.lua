-- Bloat Fly flights (Gleba's flyer). Flies drop out of the dark onto open
-- ground near the target (a grit-and-spore burst, then the fly is there),
-- hover calm for a moment, turn on the target (the calm prototype is swapped
-- for the hunter: faster, brighter, spitting), and after a while rise back
-- into the dark. They are units that fly (prototypes/gleba_fly.lua): the
-- engine moves them over walls and rock, turrets shoot them, their spit
-- deals awe-wildlife damage only, they never chart. Targets come from the
-- host (host.pick_target); flies only hunt and wander around their target.
--
-- Cost: no tick handler at all. A flight is driven by its flies' own command
-- completions (on_ai_command_completed): the calm hover is a timed wander that
-- ends in the swap to the hunter; a hunter's attack ends when its target dies
-- and it is handed the next; a fly with nothing left wanders a while; when the
-- flight's time is up the next completion sends it back up. Spore trails,
-- the breathing glow and the light are prototype-side.
local hash = require("scripts.lib.hash")
local host = require("scripts.host")
local walker = require("scripts.creatures.gleba_walker")

local fly = {}

fly.UNIT, fly.CALM = "awe-gleba-bloatfly", "awe-gleba-bloatfly-calm"
local HOVER = 150              -- calm hover after the drop (plus up to 1 s)
local LIFE = 60 * 35           -- then they rise back into the dark
local IDLE = 600               -- a fly with nothing to wreck wanders this long, then looks again
local DROP_R = 5
local S_FLY = 7331

local st = walker.st

function fly.ready() return prototypes.entity[fly.UNIT] ~= nil end

local function state()
    local s = st()
    s.flights = s.flights or {}
    s.fly_units = s.fly_units or {}     -- unit_number -> flight id
    return s
end

-- Start a flight of `size` flies. opts.drop: where they come down (default
-- `target`); opts.life: ticks before they rise. Returns the number dropped.
function fly.start(surface, target, size, opts)
    opts = opts or {}
    if not fly.ready() then return 0 end
    -- where they come down: open floor near the drop point (host.emerge_point "ceiling")
    local drop = host.emerge_point(surface, opts.drop or target, "ceiling", 0, 4)
    if not drop then return 0 end
    local s = state()
    local id = s.next_id
    s.next_id = id + 1
    local seed = (surface.map_gen_settings.seed + id * 15485863) % 2147483647
    local f = { id = id, surface = surface, target = target, born = game.tick, life = opts.life or LIFE, seed = seed,
        roused = false, n = 0 }
    local tries = 0
    local is_open = host.open_memo(surface)
    while f.n < size and tries < size * 4 do
        tries = tries + 1
        local a = hash.roll(seed, tries, 1, S_FLY) * 2 * math.pi
        local r = math.sqrt(hash.roll(seed, tries, 2, S_FLY)) * DROP_R
        local p = { x = drop.x + math.cos(a) * r, y = drop.y + math.sin(a) * r }
        if is_open(p.x, p.y) and not host.sealed(surface, p.x, p.y, "land") then
            local u = surface.create_entity { name = fly.CALM, position = p, force = "enemy" }
            if u then
                surface.create_entity { name = "awe-gleba-bloatfly-drop", position = p }
                -- the calm hover: a timed wander; its end turns it into the hunter
                u.commandable.set_command { type = defines.command.wander, radius = 3, distraction = defines.distraction.none,
                    ticks_to_wait = HOVER + math.floor(hash.roll(seed, tries, 3, S_FLY) * 60) }
                s.fly_units[u.unit_number] = id
                f.n = f.n + 1
            end
        end
    end
    if f.n == 0 then return 0 end
    s.flights[id] = f
    surface.play_sound { path = "awe-bloatfly-idle", position = drop, volume_modifier = 1 }
    log("AWE gleba flight #" .. id .. " of " .. f.n .. " over " .. math.floor(target.x) .. "," .. math.floor(target.y))
    return f.n
end

-- Target search: a flight keeps its current target (shared by all its flies)
-- until it dies, so the host is asked once per kill; "nothing left" is kept
-- for IDLE ticks. Flights asking near the same spot in the same tick share
-- one search too (a per-tick cache derived only from this tick's state).
local cache_tick, cache = -1, {}
local function pick(f)
    local t = f.tgt
    if t and t.valid then return t end
    local tick = game.tick
    if f.empty_until and tick < f.empty_until then return nil end
    if cache_tick ~= tick then cache_tick, cache = tick, {} end
    local key = f.surface.index .. ":" .. math.floor(f.target.x / 8) .. ":" .. math.floor(f.target.y / 8)
    t = cache[key]
    if t == nil or (t and not t.valid) then
        t = host.pick_target(f.surface, f.target, 8, "enemy") or false
        cache[key] = t
    end
    f.tgt = t or nil
    if not t then f.empty_until = tick + IDLE end
    return t or nil
end

local function hunt(f, u)
    local t = pick(f)
    if t then
        u.commandable.set_command { type = defines.command.attack, target = t, distraction = defines.distraction.by_damage }
    else
        -- nothing left to wreck: hang about over the target, then look again
        u.commandable.set_command { type = defines.command.wander, radius = 4, distraction = defines.distraction.by_enemy,
            ticks_to_wait = IDLE }
    end
end

local function forget(s, f, unit_number)
    s.fly_units[unit_number] = nil
    f.n = f.n - 1
    if f.n <= 0 then
        s.flights[f.id] = nil
        log("AWE gleba flight #" .. f.id .. " over")
    end
end

local function rise(s, f, u)
    local n = u.unit_number
    u.surface.create_entity { name = "awe-gleba-bloatfly-rise", position = u.position }
    u.destroy()
    forget(s, f, n)
end

-- the calm fly turns on the target: swapped for the hunter, same health
local function rouse(s, f, u)
    local n = u.surface.create_entity { name = fly.UNIT, position = u.position, force = "enemy" }
    if not n then return end
    n.health = u.health
    s.fly_units[u.unit_number] = nil
    s.fly_units[n.unit_number] = f.id
    u.destroy()
    hunt(f, n)
    if not f.roused then
        f.roused = true
        n.surface.play_sound { path = "awe-bloatfly-aggro", position = n.position, volume_modifier = 1 }
    end
end

-- on_ai_command_completed: one table lookup for any unit that is not a fly
function fly.on_command_completed(ev)
    local s = storage.gleba
    local map = s and s.fly_units
    if not map then return end
    local id = map[ev.unit_number]
    if not id then return end
    local f = s.flights[id]
    if not f then map[ev.unit_number] = nil; return end
    local u = game.get_entity_by_unit_number(ev.unit_number)
    if not (u and u.valid) then return forget(s, f, ev.unit_number) end
    if ev.tick >= f.born + f.life then return rise(s, f, u) end
    if u.name == fly.CALM then return rouse(s, f, u) end
    -- the common case: one spit done (an attack command ends after each),
    -- the flight's target still stands: spit again
    local t = f.tgt
    if t and t.valid then
        u.commandable.set_command { type = defines.command.attack, target = t, distraction = defines.distraction.by_damage }
        return
    end
    -- off open ground (over closed land or void): back over the target first
    local p = u.position
    f.open = f.open or {}   -- tile answers for this flight's life (storage)
    if not host.open_cached(f.open, f.surface, p.x, p.y) then
        u.commandable.set_command { type = defines.command.go_to_location, destination = f.target, radius = 3,
            distraction = defines.distraction.by_damage }
        return
    end
    hunt(f, u)
end

-- flights whose flies all died (no completion arrives for the dead): pruned
-- whenever flights are counted, i.e. only when a new flight is asked for
local function prune(s)
    for id, f in pairs(s.flights) do
        local alive = 0
        for n, fid in pairs(s.fly_units) do
            if fid == id then
                local u = game.get_entity_by_unit_number(n)
                if u and u.valid then alive = alive + 1 else s.fly_units[n] = nil end
            end
        end
        f.n = alive
        if alive == 0 then s.flights[id] = nil end
    end
end

function fly.count(surface_index)
    local s = state()
    prune(s)
    local n = 0
    for _, f in pairs(s.flights) do
        if not surface_index or f.surface.index == surface_index then n = n + 1 end
    end
    return n
end

function fly.stop_all()
    local s = state()
    for n in pairs(s.fly_units) do
        local u = game.get_entity_by_unit_number(n)
        if u and u.valid then u.destroy() end
    end
    s.fly_units, s.flights = {}, {}
end

return fly
