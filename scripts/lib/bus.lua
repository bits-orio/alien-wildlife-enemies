-- One event registration per event for the whole mod, so modules can
-- subscribe independently (Factorio keeps a single handler per
-- event per mod). Call bus.on / bus.nth from the main chunk only, then
-- bus.commit() once at the end of control.lua.
--
-- Filters: a subscriber's {filter="name"|"type"} list is checked by the bus
-- before calling it, and the engine-side filter is the union of all
-- subscribers' filters (none if any subscriber wants every entity).
local bus = {}

-- Who is registering (scripts/modules.lua sets it per module), so the dev
-- profiler can charge each handler's time to its module.
bus.owner = nil
local function owner() return bus.owner or "core" end

local subs = {}   -- event id -> { {fn=, names=, types=, any=}, ... }
local nths = {}   -- tick interval -> { fn, ... }
local tick_fns = {}

local function compile(filters)
    if not filters then return { any = true } end
    local s = { names = {}, types = {} }
    for _, f in pairs(filters) do
        if f.filter == "name" then s.names[f.name] = true
        elseif f.filter == "type" then s.types[f.type] = true
        else s.any = true end
    end
    return s
end

function bus.on(event, fn, filters)
    subs[event] = subs[event] or {}
    local s = compile(filters)
    s.fn = fn
    s.filters = filters
    s.owner = owner()
    table.insert(subs[event], s)
end

function bus.nth(n, fn)
    nths[n] = nths[n] or {}
    table.insert(nths[n], { fn = fn, owner = owner() })
end

-- bus.tick(fn): runs every tick. bus.tick(fn, key): runs every tick only
-- while bus.wake(key) is in force (until bus.sleep(key)), so an idle module
-- costs nothing at all: with nothing awake there is no on_tick handler.
-- Awake keys live in storage and the registration is redone in on_load from
-- them, so every client (a joining one too) registers the same handlers.
function bus.tick(fn, key)
    table.insert(tick_fns, { fn = fn, owner = owner(), key = key })
end

local tick_handler -- set in commit
local function any_always()
    for _, e in pairs(tick_fns) do
        if not e.key then return true end
    end
    return false
end
local function refresh_tick()
    if not tick_handler then return end
    local awake = storage.bus_awake
    local need = any_always() or (awake ~= nil and next(awake) ~= nil)
    script.on_event(defines.events.on_tick, need and tick_handler or nil)
end

function bus.wake(key)
    storage.bus_awake = storage.bus_awake or {}
    if storage.bus_awake[key] then return end
    storage.bus_awake[key] = true
    refresh_tick()
end

function bus.sleep(key)
    local awake = storage.bus_awake
    if not (awake and awake[key]) then return end
    awake[key] = nil
    refresh_tick()
end

function bus.awake(key)
    return storage.bus_awake ~= nil and storage.bus_awake[key] == true
end

-- Dev profiler (not saved, log output only): remote bus_profile(ticks) times
-- every handler per module for that many ticks, then logs
-- "BUS_PROF <module> calls=<n> Duration: <ms>" lines.
local prof
local function dump()
    if not prof then return end
    local p = prof
    prof = nil
    local names = {}
    for name in pairs(p.total) do names[#names + 1] = name end
    table.sort(names)
    log("BUS_PROF over " .. (game.tick - p.from) .. " ticks")
    for _, name in pairs(names) do
        log({ "", "BUS_PROF ", name, " calls=", tostring(p.calls[name]), " ", p.total[name] })
    end
end
local function call(owner_name, fn, ev)
    if not prof then return fn(ev) end
    local total = prof.total[owner_name]
    if not total then
        total = helpers.create_profiler(true)
        prof.total[owner_name], prof.calls[owner_name] = total, 0
    end
    total.restart() -- resumes without resetting: the timer sums every call
    fn(ev)
    total.stop()
    prof.calls[owner_name] = prof.calls[owner_name] + 1
    if game.tick >= prof.until_tick then dump() end
end
bus.call = call

-- Storage setup: run from on_init and on_configuration_changed (must be
-- idempotent: `storage.x = storage.x or {}`).
local init_fns = {}
function bus.init(fn)
    table.insert(init_fns, fn)
end
function bus.run_init()
    for _, fn in pairs(init_fns) do fn() end
    refresh_tick()
end

-- Remote functions from many modules under one interface (bus.INTERFACE:
-- the dev and filming interface; the public API registers its own).
bus.INTERFACE = "awe-dev"
local remotes_builtin = {
    bus_profile = function(ticks)
        prof = { total = {}, calls = {},
            from = game.tick, until_tick = game.tick + (ticks or 3600) }
    end,
    bus_profile_dump = function() dump() end,
}
local remotes = {}
function bus.remote(name, fn)
    remotes[name] = fn
end

local function matches(s, event)
    if s.any then return true end
    local e = event.entity or event.created_entity
    if not (e and e.valid) then return false end
    return s.names[e.name] or s.types[e.type] or false
end

function bus.commit()
    for event, list in pairs(subs) do
        local union, any = {}, false
        for _, s in pairs(list) do
            if s.any or not s.filters then any = true
            else for _, f in pairs(s.filters) do union[#union + 1] = f end end
        end
        local handler = function(ev)
            for _, s in pairs(list) do
                if matches(s, ev) then call(s.owner, s.fn, ev) end
            end
        end
        if any or #union == 0 then
            script.on_event(event, handler)
        else
            script.on_event(event, handler, union)
        end
    end
    for n, list in pairs(nths) do
        script.on_nth_tick(n, function(ev)
            for _, e in pairs(list) do call(e.owner, e.fn, ev) end
        end)
    end
    for k, fn in pairs(remotes_builtin) do remotes[k] = remotes[k] or fn end
    if next(remotes) then
        remote.add_interface(bus.INTERFACE, remotes)
    end
    if #tick_fns > 0 then
        tick_handler = function(ev)
            local awake = storage.bus_awake
            for _, e in pairs(tick_fns) do
                if not e.key or (awake and awake[e.key]) then call(e.owner, e.fn, ev) end
            end
        end
        if any_always() then
            script.on_event(defines.events.on_tick, tick_handler)
        end
        -- keyed handlers: (re)registered from storage on load
        script.on_load(refresh_tick)
    end
end

return bus
