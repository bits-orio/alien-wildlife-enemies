-- Gleba's wildlife.
--   * Mire Stalker (scripts/creatures/gleba_walker.lua): a spider-unit
--     pentapod that climbs out of the land after a warning, crosses
--     trampling what stands in its way, and dives back in on the far side.
--     Never digs, never charts.
--   * Bloat Flies (scripts/creatures/gleba_fly.lua): Gleba's flyer; they
--     drop out of the dark over the target, fly over walls, spit acid and
--     rise back into the dark.
--   * Mire Skitterers (scripts/creatures/gleba_swarm.lua): swarms of small
--     units that pour out of the land with the stalker or on their own,
--     then dive back in.
--
-- CPU: nothing at all while nothing is out (a keyed bus tick, woken by the
-- first creature, asleep again when the last is gone); while out, one step
-- every 30 ticks. No damage or death events: health, damage (type
-- awe-wildlife), voices, glow, light, footfalls, death and loot are all in
-- the prototypes. Filming scenes: scripts/scenes/demo_gleba.lua.
local walker = require("scripts.creatures.gleba_walker")
local swarm = require("scripts.creatures.gleba_swarm")
local fly = require("scripts.creatures.gleba_fly")
local hash = require("scripts.lib.hash")
local host = require("scripts.host")

local function is_gleba(surface, x, y) return host.is_region(surface, x, y, "gleba") end

local gleba = {}

local MAX_WALKERS, MAX_SWARMS = 1, 3
local S_KIND = 7321

local function ready()
    return prototypes.entity[walker.UNITS[1]] ~= nil
end

-- A stalker brings its own swarm out of the same wall when it emerges.
walker.on_emerge = function(w)
    local n = w.swarm_size or (3 + 3 * w.intensity)
    if n > 0 then
        swarm.start(w.surface, w.entry, { x = (w.entry.x + w.exit.x) / 2, y = (w.entry.y + w.exit.y) / 2 }, n,
            { walker_id = w.id, delay = 20 })
    end
end

-- Noise hook: intensity 1 is usually a swarm, 2+ always the stalker (with
-- its swarm). Returns true when something started.
function gleba.summon(surface, position, intensity, opts)
    opts = opts or {}
    if not (ready() and surface and surface.valid) then return false end
    if not is_gleba(surface, position.x, position.y) then return false end
    intensity = math.max(1, math.min(3, intensity or 1))
    local roll = hash.roll(surface.map_gen_settings.seed, math.floor(position.x), math.floor(position.y) + game.tick, S_KIND)
    local want_walker = opts.kind == "stalker" or (opts.kind ~= "swarm" and (intensity >= 2 or roll < 0.35))
    if want_walker and walker.count(surface.index) < MAX_WALKERS then
        local w = walker.start(surface, position, intensity, opts)
        if w then
            w.swarm_size = opts.swarm_size
            return true
        end
    end
    if swarm.count(surface.index) >= MAX_SWARMS then return false end
    local origin = gleba.edge_near(surface, position)
    if not origin then return false end
    return swarm.start(surface, origin, position, opts.swarm_size or (6 + 4 * intensity), opts) ~= nil
end

-- Where a swarm comes out near `p`: the host's emerge point ("wall": with a
-- cave host the foot of a rock face, in open country out of sight).
function gleba.edge_near(surface, p)
    return host.emerge_point(surface, p, "wall", 6, 30)
end

local BUS
local function on_tick(ev)
    if ev.tick % walker.STEP ~= 0 then return end
    local s = storage.gleba
    if s then
        walker.step(ev.tick)
        swarm.step(ev.tick)
    end
    if not s or (next(s.walkers) == nil and next(s.swarms) == nil) then BUS.sleep("gleba") end
end

-- The summoners a director calls (scripts/registry.lua).
local function fauna_wave(surface, pos, size)
    if not (ready() and is_gleba(surface, pos.x, pos.y)) then return 0 end
    if swarm.count(surface.index) >= MAX_SWARMS then return 0 end
    local origin = gleba.edge_near(surface, pos)
    if not origin then return 0 end
    size = math.max(1, math.min(24, size))
    return swarm.start(surface, origin, pos, size, {}) and size or 0
end
-- the flyer: Bloat Flies drop out of the dark over the target
local MAX_FLIGHTS = 4
local function fauna_flyer(surface, pos, size)
    if not (fly.ready() and is_gleba(surface, pos.x, pos.y)) then return 0 end
    if fly.count(surface.index) >= MAX_FLIGHTS then return 0 end
    return fly.start(surface, pos, math.max(1, math.min(12, size)), {})
end
local function fauna_boss(surface, pos, tier)
    if not (ready() and is_gleba(surface, pos.x, pos.y)) then return false end
    if walker.count(surface.index) >= MAX_WALKERS then return false end
    -- alone: escorts, if any, are the director's separate wave
    local w = walker.start(surface, pos, math.max(1, math.min(3, tier)), {})
    if w then w.swarm_size = 0 end
    return w ~= nil
end

function gleba.register(bus)
    BUS = bus
    require("scripts.registry").register("gleba", { wave = fauna_wave, flyer = fauna_flyer, boss = fauna_boss })
    -- a keyed tick: no handler at all while nothing is out; the first stalker
    -- or swarm wakes it, the handler puts itself to sleep when none are left
    walker.wake = function() bus.wake("gleba") end
    bus.init(walker.st)
    bus.tick(on_tick, "gleba")
    -- Bloat Flies need no tick: their flights run on their own command completions
    bus.on(defines.events.on_ai_command_completed, fly.on_command_completed)
end

gleba.walker, gleba.swarm, gleba.fly, gleba.ready = walker, swarm, fly, ready
return gleba
