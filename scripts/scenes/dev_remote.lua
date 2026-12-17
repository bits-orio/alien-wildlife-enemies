-- The dev and filming remote interface "awe-dev" (through the bus, so the
-- bus's profiler calls bus_profile / bus_profile_dump live here too):
--   spawn(region, role, surface_index, x, y, n)   role: wave | flyer | boss
--   raid(surface_index, x, y, intensity, roll) -> what came (a director raid there)
--   director_look() -> what came (one director look now, timer skipped)
--   plan(intensity, evo, roll, region)          the director's plan
--   pick(surface_index, x, y, r) -> name of what a creature would go for
--   is_open(surface_index, x, y) -> bool
--   region(surface_index, x, y) -> the host's answer
--   demo(family, player_index, variant, surface_index?, x?, y?) -> info
--       family: wyrm | cinder | gleba | fulgora | aquilo; with no position,
--       a spot of open land near the player (open country)
--   showcase(player_index, region, mood) -> units    every creature of a
--       region standing beside a little factory, mood "calm" or "mad"
--   stop_all(), stats(), cinema(player_index, zoom)
--   count_open(on) / count_open_dump(): count is_open calls by caller (log
--       lines "AWE_OPEN <calls> <kind> <caller>"; dev only, answers unchanged)
--   bench_open(surface_index, x, y, n) logs the time of n is_open calls on
--       the tiles around (x, y) ("AWE_BENCH is_open ...")
--   wyrm_check(), wyrm_state(), cinder_check(), gleba_check(), aquilo_check(),
--   fulgora_stats(), fulgora_spawn(surface_index, kind, x, y, n),
--   aquilo_spawn(kind, surface_index, x, y, n)
local host = require("scripts.host")
local registry = require("scripts.registry")
local plan = require("scripts.director.plan")
local raid = require("scripts.director.raid")
local director = require("scripts.director.director")
local scene = require("scripts.scenes.scene")
local showcase = require("scripts.scenes.showcase")
local crosser = require("scripts.crosser")
local cinder = require("scripts.creatures.cinder")
local gleba = require("scripts.creatures.gleba")
local aquilo = require("scripts.creatures.aquilo")

local DEMOS = {
    wyrm = require("scripts.scenes.demo_wyrm"),
    cinder = require("scripts.scenes.demo_cinder"),
    gleba = require("scripts.scenes.demo_gleba"),
    fulgora = require("scripts.scenes.demo_fulgora"),
    aquilo = require("scripts.scenes.demo_aquilo"),
}

local dev = {}

local function pos(x, y) return { x = x, y = y } end

function dev.stop_all()
    for id in pairs(crosser.list()) do crosser.stop(id) end
    cinder.stop_all()
    gleba.walker.stop_all(); gleba.swarm.stop_all(); gleba.fly.stop_all()
    aquilo.stop()
    local s = storage.fulgora
    for _, r in pairs(s and s.units or {}) do
        if r.e and r.e.valid then r.e.destroy() end
    end
end

function dev.raid(si, x, y, intensity, roll)
    local surface = game.get_surface(si)
    local region = host.region(surface, x, y)
    if not region then return nil end
    local evo = game.forces.enemy.get_evolution_factor(surface)
    local p = plan.plan(intensity or 1, evo, roll or 0.5, registry.has(region))
    return raid.run(region, surface, pos(x, y), p)
end

function dev.demo(family, pi, variant, si, x, y)
    local player = game.get_player(pi)
    local d = DEMOS[family]
    if not (player and d) then return "no such player or family" end
    local surface = si and game.get_surface(si) or player.surface
    local c = x and pos(math.floor(x), math.floor(y)) or scene.spot(player, 26, 18)
    return d.run(player, variant, surface, c)
end

-- n is_open calls over a 32x32 block around (x, y), timed.
function dev.bench_open(si, x, y, n)
    local surface = game.get_surface(si)
    local open, prof = 0, helpers.create_profiler()
    for i = 0, (n or 10000) - 1 do
        if host.is_open(surface, x - 16 + i % 32, y - 16 + math.floor(i / 32) % 32) then open = open + 1 end
    end
    prof.stop()
    log({ "", "AWE_BENCH is_open n=", tostring(n or 10000), " open=", tostring(open), " blocking=",
        tostring(#host.blocking_names()), " ", prof })
    local memo, mopen, mprof = host.open_memo(surface), 0, helpers.create_profiler()
    for i = 0, (n or 10000) - 1 do
        if memo(x - 16 + i % 32, y - 16 + math.floor(i / 32) % 32) then mopen = mopen + 1 end
    end
    mprof.stop()
    log({ "", "AWE_BENCH memo n=", tostring(n or 10000), " open=", tostring(mopen), " ", mprof })
    return open
end

local function count_dump()
    local c = host.count_open(true) or {}
    local list = {}
    for k, n in pairs(c) do list[#list + 1] = { k, n } end
    table.sort(list, function(a, b) return a[2] > b[2] end)
    for i = 1, math.min(30, #list) do log("AWE_OPEN " .. list[i][2] .. " " .. list[i][1]) end
end

local REMOTES = {
    bench_open = dev.bench_open,
    count_open = function(on) host.count_open(on) end,
    count_open_dump = count_dump,
    spawn = function(region, role, si, x, y, n) return registry[role](region, game.get_surface(si), pos(x, y), n) end,
    raid = dev.raid,
    director_look = function() return director.look(game.tick, true) end,
    plan = function(i, evo, roll, region) return plan.plan(i, evo, roll, registry.has(region)) end,
    pick = function(si, x, y, r)
        local e = host.pick_target(game.get_surface(si), pos(x, y), r or 20)
        return e and e.name or "none"
    end,
    is_open = function(si, x, y) return host.is_open(game.get_surface(si), x, y) end,
    region = function(si, x, y) return host.region(game.get_surface(si), x, y) end,
    demo = dev.demo,
    showcase = function(pi, region, mood) return showcase.run(game.get_player(pi), region, mood) end,
    stop_all = dev.stop_all,
    cinema = function(pi, zoom) scene.cinema(game.get_player(pi), zoom) end,
    wyrm_check = function() return DEMOS.wyrm.check() end,
    wyrm_state = function() return DEMOS.wyrm.state() end,
    cinder_check = function() return DEMOS.cinder.check() end,
    gleba_check = function() return DEMOS.gleba.check() end,
    aquilo_check = function()
        local out = aquilo.check()
        out.scene = DEMOS.aquilo.check()
        return out
    end,
    fulgora_stats = function() return DEMOS.fulgora.stats() end,
    fulgora_spawn = function(si, kind, x, y, n) return DEMOS.fulgora.spawn(game.get_surface(si), kind, pos(x, y), n) end,
    aquilo_spawn = function(kind, si, x, y, n) return registry[kind]("aquilo", game.get_surface(si), pos(x, y), n) end,
    stats = function()
        return { crossings = crosser.count("wyrm"), cinder = cinder.count(), embers = cinder.ember.count(),
            gleba_walkers = gleba.walker.count(), gleba_swarms = gleba.swarm.count(), aquilo = aquilo.check(),
            fulgora = DEMOS.fulgora.stats(), raids = director.state().raids }
    end,
}

function dev.register(bus)
    for name, fn in pairs(REMOTES) do bus.remote(name, fn) end
end

return dev
