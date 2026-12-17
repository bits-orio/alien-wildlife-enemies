-- Dev-only (dev/run-mp.sh, MP_WORLD in dev/harness.conf): keep the wildlife
-- out on every planet while a client joins, so a desync or a handler
-- mismatch (switchable tick handlers, render objects, Lua-local caches)
-- shows up in the join test. Runs identically on server and client (same
-- mod set, same events). Logs AWE_MP lines, which run-mp echoes.
local sites = require("sites")

script.on_init(function()
    storage.sites = sites.setup()
    log("AWE_MP world ready: " .. serpent.line(storage.sites))
end)

-- Every 15 s: a wave, a flight and a boss on every planet, through the
-- public interface; evolution climbs so later rounds bring tougher bosses.
script.on_nth_tick(900, function(ev)
    if ev.tick == 0 then return end
    local round = math.floor(ev.tick / 900)
    local parts = {}
    for _, r in pairs(sites.REGIONS) do
        local s = storage.sites[r]
        if s then
            local surface = game.get_surface(s.si)
            game.forces.enemy.set_evolution_factor(math.min(0.9, 0.2 * round), surface)
            local w = remote.call("awe", "wave", r, s.si, s.x, s.y, 6)
            local f = remote.call("awe", "flyer", r, s.si, s.x, s.y, 3)
            local b = remote.call("awe", "boss", r, s.si, s.x, s.y, 1 + round % 3)
            local out = surface.count_entities_filtered { position = { s.x, s.y }, radius = 100, force = "enemy" }
            parts[#parts + 1] = r .. "=" .. w .. "/" .. f .. "/" .. tostring(b) .. " out=" .. out
        end
    end
    log("AWE_MP round " .. round .. ": " .. table.concat(parts, ", "))
end)
