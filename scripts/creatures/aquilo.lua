-- The Aquilo wildlife (design: the media folder's aquilo/design.md). Three
-- creatures, one family glow (cyan calm, aurora violet hunting):
--   * Rime Crawler waves (scripts/creatures/aquilo_wave.lua): frost isopods
--     swarm out of the land nearest the target, bite (the bite chills),
--     retreat back into it;
--   * Shard Harrier flights (scripts/creatures/aquilo_harrier.lua): glass
--     mantas come down out of the dark over the target, pass over walls,
--     slash with chilling shards, rise back into the dark;
--   * the Glacier Hulk (scripts/creatures/aquilo_hulk.lua): a rock-and-ice
--     golem breaks out of the land, ground-pounds frost shockwaves that stop
--     machines, and walks back in (or collapses into ice blocks).
-- Summoners registered in scripts/registry.lua:
--   wave(surface, pos, size) -> count, flyer(surface, pos, size) -> count,
--   boss(surface, pos, tier) -> started.
--
-- CPU: nothing at all while nothing is out (a keyed bus tick, woken by the
-- first creature, asleep again when the last is gone and the last frozen
-- machine has thawed); while out, one step every 30 ticks with fixed
-- budgets per wave and flight. No damage or death events: health, damage
-- (awe-wildlife), the chill, voices, glow, light, deaths and corpses are all
-- in the prototypes. The one event handler is the ground-pound's script
-- trigger (on_script_trigger_effect), which fires only when a hulk lands a
-- pound. Filming scenes: scripts/scenes/demo_aquilo.lua.
local L = require("scripts.creatures.aquilo_lib")
local W = require("scripts.creatures.aquilo_wave")
local H = require("scripts.creatures.aquilo_hulk")
local R = require("scripts.creatures.aquilo_harrier")
local fauna = require("scripts.registry")
local host = require("scripts.host")

local M = {}
M.wave_mod, M.hulk_mod, M.harrier_mod, M.lib = W, H, R, L

local MAX_WAVES, MAX_FLIGHTS = 4, 4

local function allowed(surface, pos)
    return surface and surface.valid and host.is_region(surface, pos.x, pos.y, "aquilo")
        and not host.too_shallow(surface, pos.x, pos.y)
end

-- Where a wave comes out: the host's answer (a rock face, or out of sight).
local function wave_origin(surface, pos)
    return host.emerge_point(surface, pos, "wall", 5, 48)
end

function M.wave(surface, pos, size, opts)
    if not (W.ready() and allowed(surface, pos)) then return 0 end
    if W.count(surface.index) >= MAX_WAVES then return 0 end
    local origin = wave_origin(surface, pos)
    if not origin then return 0 end
    local rec = W.start(surface, origin, pos, size or 8, opts)
    return rec and rec.pending or 0
end

function M.flyer(surface, pos, size, opts)
    if not (R.ready() and allowed(surface, pos)) then return 0 end
    if R.count(surface.index) >= MAX_FLIGHTS then return 0 end
    local rec = R.start(surface, pos, size or 3, opts)
    return rec and #rec.arrivals or 0
end

function M.boss(surface, pos, tier, opts)
    if not (H.ready() and allowed(surface, pos)) then return false end
    if H.count(surface.index) >= H.MAX then return false end
    return H.start(surface, pos, tier, opts) ~= nil
end

local BUS
local function on_tick(ev)
    if ev.tick % L.STEP ~= 0 then return end
    local s = storage.aquilo
    if s then
        W.step(ev.tick)
        R.step(ev.tick)
        H.step(ev.tick)
    end
    if not s or (next(s.waves) == nil and next(s.flights) == nil and not H.busy()) then BUS.sleep("aquilo") end
end

local function on_trigger(ev)
    if ev.effect_id ~= "awe-aquilo-pound" then return end
    local surface = game.surfaces[ev.surface_index]
    local pos = ev.target_position or ev.source_position
    if surface and pos then H.frost(surface, pos) end
end

function M.check()
    local s = L.st()
    local out = { waves = W.count(), flights = R.count(), hulks = H.info(), crawlers = W.units(), harriers = R.units(),
        frozen = #s.frozen, pounds = s.pounds or 0, awake = BUS and BUS.awake("aquilo") or false }
    return out
end

function M.stop()
    W.stop_all()
    R.stop_all()
    H.stop_all()
end

function M.register(bus)
    BUS = bus
    L.wake = function() bus.wake("aquilo") end
    bus.init(L.st)
    bus.tick(on_tick, "aquilo")
    bus.on(defines.events.on_script_trigger_effect, on_trigger)
    fauna.register("aquilo", {
        wave = function(surface, pos, size) return M.wave(surface, pos, size) end,
        flyer = function(surface, pos, size) return M.flyer(surface, pos, size) end,
        boss = function(surface, pos, tier) return M.boss(surface, pos, tier) end,
    })
end

return M
