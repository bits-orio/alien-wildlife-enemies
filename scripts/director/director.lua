-- AWE's own director, for games with no host director (host rules
-- director = false switch it off: such a host raids its own way). Raids come
-- to Vulcanus, Gleba, Fulgora and Aquilo where a player force has built,
-- stronger with evolution and with the pollution (or spores) where they
-- strike. Vanilla enemies are left as they are.
--
-- CPU (servers with many teams, most of them idle): one on_nth_tick handler
-- that looks at ONE connected player per call, round robin. Raids only ever
-- target buildings near a connected player, so bases nobody is playing cost
-- nothing, and a server with nobody on it returns at once. Every roll is
-- keyed on the map seed, the tick and the player: the same on every peer.
--
-- Map settings (runtime-global): awe-raid-frequency (off, rare, normal,
-- frequent) and awe-raids-<planet> (on/off per planet).
local host = require("scripts.host")
local hash = require("scripts.lib.hash")
local registry = require("scripts.registry")
local plan = require("scripts.director.plan")
local raid = require("scripts.director.raid")

local director = {}

director.CHECK = 300                  -- ticks between looks (one player per look)
local MINUTE = 60 * 60
local PERIOD = { rare = 25 * MINUTE, normal = 12 * MINUTE, frequent = 5 * MINUTE }
local RETRY = 2 * MINUTE              -- nothing built near the player: look again later
local REACH = 48                      -- tiles around the player a raid may target
local S_ROLL, S_GAP = 8201, 8202

local function st()
    storage.director = storage.director or { cursor = 0, next = {}, raids = 0 }
    return storage.director
end

local function frequency()
    local s = settings.global["awe-raid-frequency"]
    return s and s.value or "normal"
end

local function planet_on(region)
    local s = settings.global["awe-raids-" .. region]
    return s == nil or s.value == true
end

-- Pollution (spores on Gleba) where the raid strikes: 1 quiet .. 3 heavy.
function director.intensity(surface, pos)
    local p = surface.get_pollution(pos)
    return p >= 300 and 3 or p >= 30 and 2 or 1
end

local function next_gap(seed, tick, key, period)
    return math.floor(period * (0.7 + 0.6 * hash.roll(seed, tick % 65521, key, S_GAP)))
end

-- A raid on the surface `player` stands on, at the building nearest them
-- that is worth wrecking. Returns the description or nil.
function director.raid_near(player, region)
    local surface = player.surface
    local target = host.pick_target(surface, player.position, REACH, "enemy")
    if not target then return nil end
    local pos = target.position
    local seed = surface.map_gen_settings.seed
    local roll = hash.roll(seed, game.tick % 65521, player.index, S_ROLL)
    local evo = game.forces.enemy.get_evolution_factor(surface)
    local p = plan.plan(director.intensity(surface, pos), evo, roll, registry.has(region))
    local who = raid.run(region, surface, { x = pos.x, y = pos.y }, p)
    log("AWE director raid " .. surface.name .. " " .. math.floor(pos.x) .. "," .. math.floor(pos.y) .. " by " .. tostring(who))
    return who
end

-- The next connected player in turn, or nil.
local function next_player(s)
    local players = game.connected_players
    local n = #players
    if n == 0 then return nil end
    s.cursor = s.cursor % n + 1
    return players[s.cursor]
end

-- One look: the next connected player in turn. A look that is not due
-- returns after a table lookup; `force_now` skips the timer (dev and tests).
function director.look(tick, force_now)
    local freq = frequency()
    if freq == "off" and not force_now then return nil end
    local s = st()
    local player = next_player(s)
    if not player then return nil end
    local force = player.force
    if force.name == "enemy" or force.name == "neutral" then return nil end
    local key = player.surface_index * 65536 + force.index
    local due = s.next[key]
    if due and tick < due and not force_now then return nil end
    local region = host.region(player.surface, player.position.x, player.position.y)
    if not (region and planet_on(region) and registry.get(region)) then return nil end
    local period = PERIOD[freq] or PERIOD.normal
    local seed = player.surface.map_gen_settings.seed
    if not due and not force_now then
        s.next[key] = tick + next_gap(seed, tick, player.index, period) -- the first raid waits a full period
        return nil
    end
    local who = director.raid_near(player, region)
    s.next[key] = tick + (who and next_gap(seed, tick, player.index, period) or RETRY)
    if who then s.raids = s.raids + 1 end
    return who
end

function director.enabled()
    return host.rules().director
end

function director.register(bus)
    if not director.enabled() then return end
    bus.init(st)
    bus.nth(director.CHECK, function(ev) director.look(ev.tick) end)
end

director.state = st
return director
