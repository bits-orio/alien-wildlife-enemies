-- AWE test suite (dev/run-tests.sh, TEST_MOD in dev/harness.conf). An open
-- Space Age game with no host mod: every planet surface is created with a
-- little factory on it, then
--   * every role (wave, flyer, boss) of every planet is summoned through the
--     public "awe" interface and its creatures must appear;
--   * the director's plan is deterministic, and one director look raids the
--     player's base;
--   * with no host rules, walls take wildlife damage (vanilla behaviour);
--   * the open-world host defaults answer (region, is_open).
-- Prints AWE_TEST PASS/FAIL lines, then AWE_TEST DONE, then finish_test.
local sites = require("sites")

local fails = 0
local function check(name, ok, why)
    if ok then
        log("AWE_TEST PASS " .. name)
    else
        fails = fails + 1
        log("AWE_TEST FAIL " .. name .. ": " .. tostring(why or ""))
    end
end

local function stalkers(prefix)
    local out = {}
    for t = 1, 3 do
        out[#out + 1] = prefix .. t
        out[#out + 1] = prefix .. t .. "-mad"
    end
    return out
end

local ROLE_NAMES = {
    vulcanus = { wave = { "awe-cinder-mite", "awe-cinder-mite-calm" }, flyer = { "awe-emberwing", "awe-emberwing-calm" },
        boss = { "awe-wyrm-hitbox" } },
    gleba = { wave = { "awe-gleba-skitterer", "awe-gleba-skitterer-mad" }, flyer = { "awe-gleba-bloatfly", "awe-gleba-bloatfly-calm" },
        boss = stalkers("awe-gleba-stalker-") },
    fulgora = { wave = { "awe-scrap-skitter", "awe-scrap-skitter-calm" }, flyer = { "awe-arc-wraith", "awe-arc-wraith-calm" },
        boss = { "awe-scrap-mimic", "awe-scrap-mimic-calm", "awe-scrap-mimic-dormant-1", "awe-scrap-mimic-dormant-2",
            "awe-scrap-mimic-dormant-3", "awe-scrap-mimic-dormant-4" } },
    aquilo = { wave = { "awe-rime-crawler", "awe-rime-crawler-calm" }, flyer = { "awe-shard-harrier", "awe-shard-harrier-calm" },
        boss = { "awe-glacier-hulk-1", "awe-glacier-hulk-2", "awe-glacier-hulk-calm-1", "awe-glacier-hulk-calm-2" } },
}
local ROLES = { "wave", "flyer", "boss" }

script.on_init(function()
    local fp = remote.interfaces.freeplay
    if fp and fp.set_skip_intro then remote.call("freeplay", "set_skip_intro", true) end
    if fp and fp.set_disable_crashsite then remote.call("freeplay", "set_disable_crashsite", true) end
    storage.sites = sites.setup()
    storage.seen = {}
end)

local function host_defaults()
    for _, r in pairs(sites.REGIONS) do
        local s = storage.sites[r]
        check("site_" .. r, s ~= nil, "no land found")
        if s then
            check("region_default_" .. r, remote.call("awe-dev", "region", s.si, s.x, s.y) == r)
            check("open_land_" .. r, remote.call("awe-dev", "is_open", s.si, s.x, s.y) == true)
        end
    end
    check("region_default_nauvis", remote.call("awe-dev", "region", 1, 0, 0) == nil)
    local v = storage.sites.vulcanus
    check("ungenerated_closed", v and remote.call("awe-dev", "is_open", v.si, 100000, 100000) == false)
    local lava = v and game.get_surface(v.si).find_tiles_filtered { name = "lava", limit = 1 }[1]
    check("lava_open", lava and remote.call("awe-dev", "is_open", v.si, lava.position.x, lava.position.y) == true,
        lava and "lava closed" or "no lava tile")
end

local function plans()
    local a = remote.call("awe", "plan", 2, 0.5, 0.3, "vulcanus")
    local b = remote.call("awe", "plan", 2, 0.5, 0.3, "vulcanus")
    check("plan_deterministic", serpent.line(a) == serpent.line(b), serpent.line(a) .. " vs " .. serpent.line(b))
    local big = remote.call("awe", "plan", 3, 1, 0.05, "vulcanus")
    check("plan_bosses_late", big.bosses >= 2 and big.tier == 3, serpent.line(big))
    local calm = remote.call("awe", "plan", 1, 0, 0.99, "gleba")
    check("plan_wave_early", calm.bosses == 0 and calm.wave + calm.flyers == 5, serpent.line(calm))
    for _, r in pairs(sites.REGIONS) do
        local h = remote.call("awe", "has", r)
        check("has_" .. r, h.wave and h.flyer and h.boss, serpent.line(h))
    end
end

local function director()
    local v = storage.sites.vulcanus
    local player = game.get_player(1)
    if not (v and player) then return check("director_raid", false, "no site or player") end
    player.teleport({ v.x, v.y + 7 }, game.get_surface(v.si))
    local who = remote.call("awe-dev", "director_look")
    check("director_raid", who ~= nil, "nothing came")
    log("AWE_TEST director raid: " .. tostring(who))
end

-- No host rules: a creature's bite and a scripted wildlife hit both hurt walls.
local function walls_setup()
    local surface = game.surfaces.nauvis
    local c = sites.find(surface, 80, 80, 4, 4)
    if not c then return check("wall_site", false, "no land") end
    local wall = surface.create_entity { name = "stone-wall", position = { c.x + 0.5, c.y + 0.5 }, force = "player" }
    local mite = surface.create_entity { name = "awe-cinder-mite", position = { c.x + 2.5, c.y + 0.5 }, force = "enemy" }
    if mite then mite.commandable.set_command { type = defines.command.attack, target = wall, distraction = defines.distraction.none } end
    local w2 = surface.create_entity { name = "stone-wall", position = { c.x - 3.5, c.y - 3.5 }, force = "player" }
    local before = w2.health
    w2.damage(40, "enemy", "awe-wildlife")
    check("wall_takes_wildlife_damage", w2.health < before, tostring(w2.health))
    storage.wall = wall
end

-- No host rules: the protection pass never ran, vanilla stays as it was.
local function vanilla_untouched()
    local mask = prototypes.entity["stone-wall"].trigger_target_mask
    check("wall_mask_untouched", mask["awe-protected"] == nil, serpent.line(mask))
    local ok, kind = pcall(function()
        return prototypes.entity["small-biter"].attack_parameters.ammo_type.action[1].type
    end)
    check("vanilla_melee_untouched", ok and kind == "direct", tostring(kind))
end

local function summon_all()
    for _, r in pairs(sites.REGIONS) do
        local s = storage.sites[r]
        if s then
            check("summon_" .. r .. "_wave", remote.call("awe", "wave", r, s.si, s.x, s.y, 8) > 0)
            check("summon_" .. r .. "_flyer", remote.call("awe", "flyer", r, s.si, s.x, s.y, 4) > 0)
            check("summon_" .. r .. "_boss", remote.call("awe", "boss", r, s.si, s.x, s.y, 1) == true)
        end
    end
end

local function watch()
    for _, r in pairs(sites.REGIONS) do
        local s = storage.sites[r]
        local surface = s and game.get_surface(s.si)
        for _, role in pairs(ROLES) do
            local key = r .. "_" .. role
            if surface and not storage.seen[key] then
                local n = surface.count_entities_filtered { position = { s.x, s.y }, radius = 100, name = ROLE_NAMES[r][role] }
                if n > 0 then
                    storage.seen[key] = game.tick
                    check("appear_" .. key, true)
                end
            end
        end
    end
end

local function finish()
    for _, r in pairs(sites.REGIONS) do
        for _, role in pairs(ROLES) do
            if not storage.seen[r .. "_" .. role] then check("appear_" .. r .. "_" .. role, false, "none seen") end
        end
    end
    local w = storage.wall
    check("wall_hurt_by_creature", w and w.valid and w.health < w.max_health or (w and not w.valid),
        w and w.valid and w.health or "gone")
    log("AWE_TEST stats " .. serpent.line(remote.call("awe-dev", "stats")))
    log("AWE_TEST DONE")
    script.finish_test(fails == 0)
end

-- HARNESS_ARG=idle: AWE's idle cost. A player stands in a base on Vulcanus
-- with nothing out; AWE's bus profiler runs 3600 ticks and logs BUS_PROF
-- lines per module (none at all for a module that never ran).
local function idle_profile(t)
    if t == 30 then
        local v = storage.sites.vulcanus
        game.get_player(1).teleport({ v.x, v.y + 7 }, game.get_surface(v.si))
        remote.call("awe-dev", "bus_profile", 3600)
        log("AWE_TEST idle profile from tick " .. t)
    elseif t == 3660 then
        remote.call("awe-dev", "bus_profile_dump")
        local s = remote.call("awe-dev", "stats")
        check("idle_nothing_out", s.cinder == 0 and s.crossings == 0 and s.gleba_walkers == 0, serpent.line(s))
        log("AWE_TEST DONE")
        script.finish_test(fails == 0)
    end
end

script.on_nth_tick(30, function(ev)
    local t = ev.tick
    if script.test_arg == "idle" then return idle_profile(t) end
    if t == 30 then
        host_defaults()
        plans()
        director()
        walls_setup()
        vanilla_untouched()
        local v = storage.sites.vulcanus
        remote.call("awe-dev", "bench_open", v.si, v.x, v.y, 10000) -- logs AWE_BENCH
    elseif t == 60 then
        summon_all()
    elseif t >= 90 and t < 1500 then
        watch()
    elseif t == 1500 then
        finish()
    end
end)
