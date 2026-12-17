-- Crossings: a scripted creature rises out of the land after a warning,
-- crosses open ground wrecking what stands in its way, and sinks back into
-- the land on the far side. Used by the Magma Wyrm (scripts/creatures/wyrm.lua);
-- the Gleba walker uses plan() and is_open(). Generic: nothing here knows
-- about wyrms. Where the land has faces (a host's rock, see the host rules)
-- it comes out of one face and goes into another; in open country it
-- burrows up and down (scripts/crosser_plan.lua).
--
-- Rules it keeps:
--   * never digs: no blocking or cover entity is touched, no tile is
--     changed, no chunk is generated, nothing is charted;
--   * nothing shows outside the open span: a segment exists only while its
--     centre is over a shown sample of the track (open ground or a pool);
--   * a host can spare it from its own hazards by name: every prototype is
--     named "awe-..." (a host spares that prefix from its collapses);
--   * fair: a warning plays at the entry point for spec.warn_ticks first;
--   * deterministic and multiplayer-safe: rolls from scripts/lib/hash.lua,
--     state in storage.crosser.
--
-- CPU (the mod runs with many teams on one server):
--   * idle costs one table lookup per tick (no crossing out: return);
--   * a crossing nobody is near ("ghost": no player within VIEW tiles and
--     none of their buildings near the body) only advances its path every
--     GHOST_STEP ticks: no entity, no render object, no API call;
--   * damage is engine work: bites are explosion prototypes whose area
--     trigger deals the damage (spec.bite / spec.crush), the shared health
--     pool is polled from the hitboxes every POLL ticks (no
--     on_entity_damaged handler);
--   * visuals only while a player is within VIEW tiles: every layer of a
--     segment is a render object targeted at its hitbox (moving the hitbox
--     moves them all), glow pulse, embers and light are animations, so the
--     per-tick work is one teleport per visible segment plus a frame change
--     when its heading crosses a direction step.
--
-- API
--   crosser.define(bus, kind, spec)   call once from a module's register(bus)
--   crosser.start(kind, surface, position, intensity, opts) -> id, c | nil
--       opts: orientation = 0..1 (preferred heading), strict = true (only
--       that heading), salt = n (roll seed), health = n, warn_ticks = n
--   crosser.plan(surface, position, opts, body_len, spec) -> plan | nil
--       (no side effects; plan.px/py = track, entry/exit, entry_s/exit_s)
--   crosser.is_open(surface, x, y) -> bool   open ground or a pool (host.is_open)
--   crosser.count(kind, surface_index) -> active crossings of that kind
--   crosser.list() -> storage table of active crossings (read-only use)
--   crosser.kill(id) / crosser.stop(id)   die now / vanish now
--   crosser.state(id) -> { phase, mood, watched, engaged, visible, hp, max_hp }
--
-- spec (static, in code; storage keeps only the kind name):
--   speed = tiles/tick or function(intensity) (hunting); calm_speed = factor
--       while calm (it cruises, then surges when it hunts)
--   segments = function(intensity) -> { type | {type, gap, scale}, ... } head first
--   types = { [type] = {
--       anim = "animation" | { "pose0", ... }   frames are directions
--       glow = "animation" | { ... }   additive twin (same layout), tinted
--       shadow = "animation"   draw_as_shadow twin
--       dirs = 64, shadow_dirs = 32, gap = tiles behind the previous segment, scale = 1
--       plume = { calm = "animation", hunt = "animation", height = tiles }
--       pose_seq = { calm = {...}, hunt = {...} }, pose_ticks = 6
--   } }
--   hitbox = entity name (targetable stand-in, collision-free)
--   health = function(intensity) -> hit points of the shared pool
--   bite = projectile name (head, while hunting), crush = projectile name
--       (body): zero-length projectiles whose action deals the damage
--   bite_every = 15, crush_every = 10 (one segment per call, round robin)
--   glow_tint = { calm = {r,g,b,a}, hunt = {...} }
--   light = { calm = {scale, intensity, color?}, hunt = {...}, color = {r,g,b} }
--   drip = trivial-smoke name, drip_every = 20
--   bloom = sprite drawn on the floor ahead of the head while hunting
--   warn_ticks, warn_anim (animation, played once over the warning),
--   warn_glow (animation, looping), warn_text, emerge = explosion name
--   sounds = { rumble, move, idle, aggro, death, agitated?, tell? }   sound
--       prototype names; tell plays as the warning starts; while hunting it
--       calls agitated every few seconds (aggro once, as it turns)
--   render_layer = "object" (beside a face), open_layer = "higher-object-under"
--   shadow_layer = "lower-object", plume_layer = "higher-object-above"
--   min_span, max_span, wiggle = { amp, wave }, bow
--   arch = { rise, sink, hump, cruise, swim, wave, lip_front?, lip_back? }
--       (optional) the body swims through the ground in height: segments
--       come up from `sink` tiles below ground at each end to a `hump`
--       `rise` tiles in, then settle to `cruise` with a `swim` wave of
--       length `wave`. The art stays level: colour, glow and plume are drawn
--       0.707 h higher (the 45 deg camera), the shadow 1.02 h further east
--       (the vanilla sun). Updated only while watched, with the frame
--       update. lip_front / lip_back: sprites of the rubble rim drawn over /
--       under the body at each hole (front over the sinking segments).
--   on_death(c, surface, position), on_finish(c)
--   on_mood(c, mood) (optional)
local hash = require("scripts.lib.hash")
local host = require("scripts.host")
local crosser_plan = require("scripts.crosser_plan")

local crosser = {}

local STEP = crosser_plan.STEP -- path sample spacing (tiles)
local HITBOX_HEALTH = 100000
local GHOST_STEP = 30     -- ticks between path steps of an unwatched, unengaged crossing
local SCAN = 30           -- ticks between mood / watcher / engagement scans
local GHOST_SCAN = 90     -- the same for a ghost
local POLL = 10           -- ticks between health-pool polls
local VIEW = 72           -- a player this close sees it (tiles)
local ENGAGE = 20         -- player-force entities this close to the body engage it
local HUNT_R = 6.5        -- targets this close ahead of the head: it hunts
local LAYER_CHECK = 15
local S_FX = 7104
local LIP_TTL = 900       -- ticks spec.arch's rubble rims stay after the crossing ends

local KINDS = {}
local tick_registered = false
local BUS -- the event bus, for waking the tick handler only while crossing

local function st()
    local s = storage.crosser
    if not s then
        s = { next_id = 1, active = {} }
        storage.crosser = s
    end
    return s
end

-- ── geometry ───────────────────────────────────────────────────────────────

function crosser.is_open(surface, x, y)
    return host.is_open(surface, x, y)
end

-- (see scripts/crosser_plan.lua: face to face, or virtual faces in open country)
function crosser.plan(surface, position, opts, body_len, spec)
    return crosser_plan.plan(surface, position, opts, body_len, spec)
end

local function at(c, s)
    if s <= 0 then return c.px[1], c.py[1] end
    local idx = s / STEP
    local i = math.floor(idx)
    if i >= c.n - 1 then return c.px[c.n], c.py[c.n] end
    local f = idx - i
    return c.px[i + 1] + (c.px[i + 2] - c.px[i + 1]) * f, c.py[i + 1] + (c.py[i + 2] - c.py[i + 1]) * f
end

local function heading(c, s)
    local x1, y1 = at(c, s - 0.6)
    local x2, y2 = at(c, s + 0.6)
    return (math.atan2(x2 - x1, -(y2 - y1)) / (2 * math.pi)) % 1
end

-- Which samples show was decided by the plan (plan.open), so visibility
-- is a table lookup, not a tile query, in the per-tick loop.
local function open_at(c, s)
    if s <= 0 then return false end
    local i = math.floor(s / STEP + 0.5) + 1
    return c.open[i] == true
end

-- ── helpers ────────────────────────────────────────────────────────────────

local function play(c, which, pos, vol)
    local path = KINDS[c.kind].sounds and KINDS[c.kind].sounds[which]
    if path then c.surface.play_sound { path = path, position = pos, volume_modifier = vol or 1 } end
end

local function destroy(obj) if obj and obj.valid then obj.destroy() end end

local function pick(v, mood)
    if type(v) == "table" and (v.calm or v.hunt) then return v[mood] or v.calm end
    return v
end

local function anim_of(t, key, pose)
    local a = t[key]
    if type(a) == "table" then return a[(pose or 0) + 1] or a[1] end
    return a
end

function crosser.count(kind, surface_index)
    local n = 0
    for _, c in pairs(st().active) do
        if c.kind == kind and (not surface_index or c.surface.index == surface_index) then n = n + 1 end
    end
    return n
end

function crosser.list() return st().active end

local function body_offsets(spec, types, gaps)
    local offs, acc = {}, 0
    for i, t in ipairs(types) do
        acc = acc + (i > 1 and (gaps[i] or spec.types[t].gap or 1.5) or 0)
        offs[i] = acc
    end
    return offs, acc
end

-- ── start and warning ──────────────────────────────────────────────────────

function crosser.start(kind, surface, position, intensity, opts)
    local spec = KINDS[kind]
    if not spec then return nil end
    opts = opts or {}
    intensity = math.max(1, math.min(3, intensity or 1))
    local types, gaps, scales = {}, {}, {}
    for i, t in ipairs(spec.segments(intensity)) do
        if type(t) == "table" then types[i], gaps[i], scales[i] = t[1], t[2], t[3] else types[i] = t end
        scales[i] = scales[i] or spec.types[types[i]].scale or 1
    end
    local offs, body_len = body_offsets(spec, types, gaps)
    local plan = crosser.plan(surface, position, opts, body_len, spec)
    if not plan then return nil end
    local s = st()
    local id = s.next_id
    s.next_id = id + 1
    local hp = opts.health or spec.health(intensity)
    local speed = type(spec.speed) == "function" and spec.speed(intensity) or spec.speed or 0.1
    local warn_ticks = opts.warn_ticks or spec.warn_ticks or 240
    local c = {
        id = id, kind = kind, surface = surface, intensity = intensity,
        px = plan.px, py = plan.py, n = plan.n, entry_s = plan.entry_s, exit_s = plan.exit_s,
        entry = plan.entry, exit = plan.exit, body_len = body_len, open = plan.open, near = plan.near,
        s = plan.entry_s - 1.0, speed = speed, types = types, offs = offs, scales = scales,
        phase = "warn", t0 = game.tick, warn_until = game.tick + warn_ticks,
        hp = hp, max_hp = hp, segs = {}, warn = {},
        mood = "calm", watched = false, engaged = false, active = false,
        next_scan = game.tick + warn_ticks, next_idle = 0, next_aggro = 0, hunt_until = 0, rr = 1,
        -- rear segments tuck under the one ahead, so newer (rear) segments
        -- are drawn behind older ones, except when heading north (away from
        -- the camera: there the rear is nearer and overlaps)
        north = plan.exit.y < plan.entry.y - 0.25 * math.abs(plan.exit.x - plan.entry.x),
        seed = (surface.map_gen_settings.seed + id * 7919) % 2147483647,
    }
    for i = 1, #types do c.segs[i] = { visible = false, dir = -1, pose = -1 } end
    s.active[id] = c
    if BUS then BUS.wake("crosser") end
    -- warning: animated cracks growing over the warn time, a hot fissure
    -- glow, a light, a dashed track, a rumble and a flying text
    local w = c.warn
    if spec.warn_anim then
        w.cracks = rendering.draw_animation { animation = spec.warn_anim, surface = surface, target = c.entry,
            render_layer = "decals", animation_speed = (spec.warn_frames or 16) / warn_ticks,
            animation_offset = -game.tick * (spec.warn_frames or 16) / warn_ticks,
            orientation = hash.roll(c.seed, 1, 2, S_FX), time_to_live = warn_ticks + 900 }
    end
    if spec.warn_glow then
        w.glow = rendering.draw_animation { animation = spec.warn_glow, surface = surface, target = c.entry,
            render_layer = "decals", animation_speed = 0.5, time_to_live = warn_ticks + 60 }
    end
    w.light = rendering.draw_light { sprite = "utility/light_medium", surface = surface, target = c.entry,
        scale = 4, intensity = 0.7, color = { 1, 0.45, 0.12 }, minimum_darkness = 0, time_to_live = warn_ticks + 30 }
    local track_end = math.min(c.exit_s, c.entry_s + 12)
    local ss = c.entry_s
    while ss < track_end do
        local x1, y1 = at(c, ss)
        local x2, y2 = at(c, ss + 1)
        if open_at(c, ss) then
            rendering.draw_line { surface = surface, from = { x1, y1 }, to = { x2, y2 },
                color = { r = 0.55, g = 0.16, b = 0.03, a = 0.55 }, width = 3, dash_length = 0.5, gap_length = 0.35,
                render_layer = "decals", time_to_live = warn_ticks }
        end
        ss = ss + 1
    end
    play(c, "rumble", c.entry, 1)
    play(c, "tell", c.entry, 1)
    c.mid_rumble = c.t0 + math.floor(warn_ticks * 0.55)
    for _, player in pairs(game.connected_players) do
        if player.surface == surface and (player.position.x - c.entry.x) ^ 2 + (player.position.y - c.entry.y) ^ 2 < 70 * 70 then
            player.create_local_flying_text { text = spec.warn_text or "The ground trembles...", position = { c.entry.x, c.entry.y - 1.5 },
                color = { 1, 0.5, 0.2 }, time_to_live = 150, speed = 0.4 }
        end
    end
    log("AWE crosser " .. kind .. " #" .. id .. " entry " .. math.floor(c.entry.x) .. "," .. math.floor(c.entry.y)
        .. " exit " .. math.floor(c.exit.x) .. "," .. math.floor(c.exit.y) .. " span " .. (c.exit_s - c.entry_s) .. " hp " .. hp)
    return id, c
end

-- ── segments ───────────────────────────────────────────────────────────────

local function hitbox_health(c)
    return math.max(1, HITBOX_HEALTH * c.hp / c.max_hp)
end

-- Height of the body at path distance s (spec.arch), quantised to 1/32 tile.
local function arch_h(c, a, s)
    local d = math.min(s - c.entry_s, c.exit_s - s)
    local R = a.rise or 3
    local u = math.max(0, math.min(1, d / R))
    local h = -(a.sink or 0) + ((a.sink or 0) + (a.hump or 0.6)) * math.sin(u * math.pi / 2)
    if d > R then
        local v = math.min(1, (d - R) / R)
        v = v * v * (3 - 2 * v)
        h = h + ((a.cruise or 0.25) - (a.hump or 0.6)) * v + (a.swim or 0) * math.sin(2 * math.pi * s / (a.wave or 12)) * v
    end
    return math.floor(h * 32 + 0.5) / 32
end
local SHOW_UP, SHADOW_EAST = 0.7071, 1.02

local function lift_targets(t, seg, sc)
    local h = seg.h or 0
    local up = { entity = seg.hb, offset = { 0, -SHOW_UP * h } }
    return up, { entity = seg.hb, offset = { SHADOW_EAST * math.max(0, h), 0 } },
        { entity = seg.hb, offset = { 0, -(t.plume and t.plume.height or 1) * sc - SHOW_UP * h } }
end

local function seg_visuals(c, i, seg)
    local spec = KINDS[c.kind]
    local t = spec.types[c.types[i]]
    local sc = c.scales[i]
    local hb = seg.hb
    local frame = seg.dir >= 0 and seg.dir or 0
    if spec.arch then seg.h = arch_h(c, spec.arch, c.s - c.offs[i]) end
    local up, down, plume_at = lift_targets(t, seg, sc)
    seg.shadow = t.shadow and rendering.draw_animation { animation = t.shadow, surface = c.surface, target = down,
        animation_speed = 0, animation_frame = math.floor(frame * (t.shadow_dirs or t.dirs or 64) / (t.dirs or 64)), render_layer = spec.shadow_layer or "lower-object", x_scale = sc, y_scale = sc }
    local layer = spec.render_layer or "object"
    seg.layer = layer
    seg.obj = rendering.draw_animation { animation = anim_of(t, "anim", seg.pose), surface = c.surface, target = up,
        animation_speed = 0, animation_frame = frame, render_layer = layer, x_scale = sc, y_scale = sc }
    if t.glow then
        seg.glow = rendering.draw_animation { animation = anim_of(t, "glow", seg.pose), surface = c.surface, target = up,
            animation_speed = 0, animation_frame = frame, render_layer = layer, x_scale = sc, y_scale = sc,
            tint = pick(spec.glow_tint, c.mood) }
    end
    if t.plume then
        seg.plume = rendering.draw_animation { animation = pick(t.plume, c.mood), surface = c.surface,
            target = plume_at, render_layer = spec.plume_layer or "higher-object-above",
            animation_speed = 1, animation_offset = i * 11 + c.id * 5, x_scale = sc, y_scale = sc }
    end
    if t.light and spec.light then
        local l = pick(spec.light, c.mood)
        seg.light = rendering.draw_light { sprite = "utility/light_medium", surface = c.surface, target = hb,
            scale = l[1] * sc, intensity = l[2], color = l[3] or spec.light.color, minimum_darkness = 0 }
    end
    if not c.north then
        if seg.glow then seg.glow.move_to_back() end
        seg.obj.move_to_back()
    end
end

local function seg_visuals_off(seg)
    destroy(seg.obj); destroy(seg.glow); destroy(seg.shadow); destroy(seg.plume); destroy(seg.light)
    seg.obj, seg.glow, seg.shadow, seg.plume, seg.light = nil, nil, nil, nil, nil
end

local function seg_hide(c, seg)
    seg_visuals_off(seg)
    if seg.hb and seg.hb.valid then seg.hb.destroy() end
    seg.hb = nil
end

local function cleanup(c, keep_ttl)
    for _, seg in pairs(c.segs) do
        if keep_ttl and seg.obj and seg.obj.valid and seg.hb and seg.hb.valid then
            -- leave the body: re-target its layers to fixed positions
            local pos = seg.hb.position
            for _, o in pairs({ seg.obj, seg.shadow, seg.glow }) do
                if o and o.valid then o.target = pos; o.time_to_live = keep_ttl end
            end
            destroy(seg.plume); destroy(seg.light)
            seg.hb.destroy()
        else
            seg_hide(c, seg)
        end
    end
    destroy(c.head_light); destroy(c.bloom)
    local w = c.warn
    destroy(w.light); destroy(w.glow)
    for _, o in pairs(c.lips or {}) do
        if o.valid then o.time_to_live = LIP_TTL end
    end
    st().active[c.id] = nil
end

local function set_mood(c, mood, tick)
    if c.mood == mood then return end
    c.mood = mood
    local spec = KINDS[c.kind]
    if mood == "hunt" and tick >= c.next_aggro then
        local hp = c.head_pos
        if hp then play(c, "aggro", hp, 1) end
        c.next_aggro = tick + 480
    end
    if c.watched then
        local tint = pick(spec.glow_tint, mood)
        for i, seg in ipairs(c.segs) do
            local t = spec.types[c.types[i]]
            if seg.glow and seg.glow.valid then seg.glow.color = tint end
            if seg.plume and seg.plume.valid then seg.plume.animation = pick(t.plume, mood) end
            if seg.light and seg.light.valid then
                local l = pick(spec.light, mood)
                seg.light.scale = l[1] * c.scales[i]; seg.light.intensity = l[2]
                if l[3] then seg.light.color = l[3] end
            end
        end
        if c.bloom and c.bloom.valid then c.bloom.visible = mood == "hunt" end
    end
    if spec.on_mood then spec.on_mood(c, mood) end
end

local function set_watched(c, on)
    if c.watched == on then return end
    c.watched = on
    for i, seg in ipairs(c.segs) do
        if seg.hb and seg.hb.valid then
            if on then seg_visuals(c, i, seg) else seg_visuals_off(seg) end
        end
    end
    if not on then destroy(c.bloom); c.bloom = nil end
end

-- One scan every SCAN ticks: who is watching, is any player building near
-- the body (hitboxes needed), is a target close ahead of the head (hunt).
local function scan(c, tick)
    local spec = KINDS[c.kind]
    local surface = c.surface
    local hx, hy = at(c, c.s)
    local mx, my = at(c, c.s - c.body_len / 2)
    local watched = false
    for _, p in pairs(game.connected_players) do
        if p.surface == surface then
            local pp = p.position
            if (pp.x - mx) ^ 2 + (pp.y - my) ^ 2 < VIEW * VIEW then watched = true; break end
        end
    end
    -- engaged: a military target (turret, character...) of a force the
    -- enemy attacks near the head (the body follows the head's path, so it
    -- stays engaged while the body passes). find_nearest_enemy uses the
    -- engine's target index, not a scan of every rock in the radius.
    local engaged = tick < (c.engaged_until or 0)
    if not engaged and surface.find_nearest_enemy { position = { hx, hy }, max_distance = ENGAGE, force = "enemy" } then
        engaged = true
        c.engaged_until = tick + math.floor(c.body_len / (c.speed * (spec.calm_speed or 1))) + 2 * SCAN
    end
    local hunting = tick < c.hunt_until
    if open_at(c, c.s + 2) or open_at(c, c.s) then
        local o = heading(c, c.s)
        local ax, ay = hx + math.sin(o * 2 * math.pi) * 3, hy - math.cos(o * 2 * math.pi) * 3
        local prey = surface.find_nearest_enemy_entity_with_owner { position = { ax, ay }, max_distance = HUNT_R, force = "enemy" }
        if prey and (prey.type == "wall" or prey.type == "gate") then
            -- walls don't count: is anything else there?
            local all = surface.count_entities_filtered { position = { ax, ay }, radius = HUNT_R, force = { "enemy", "neutral" },
                invert = true, limit = 12 }
            local walls = surface.count_entities_filtered { position = { ax, ay }, radius = HUNT_R, type = { "wall", "gate" }, limit = 12 }
            if all <= walls then prey = nil end
        end
        if prey then
            hunting = true
            engaged = true
            c.hunt_until = tick + math.floor(c.body_len / c.speed) + 60
            c.engaged_until = math.max(c.engaged_until or 0, c.hunt_until)
        end
    end
    c.engaged = engaged
    set_watched(c, watched)
    set_mood(c, hunting and "hunt" or "calm", tick)
    c.active = watched or engaged
    -- a ghost (nobody near, nothing near) rescans less often
    c.next_scan = tick + (c.active and SCAN or GHOST_SCAN)
end

-- ── movement ───────────────────────────────────────────────────────────────

-- A strike is a zero-length projectile prototype: it carries the enemy
-- force, so its area trigger hits only the forces the enemy attacks.
local function strike(c, name, pos, source)
    c.surface.create_entity { name = name, position = pos, target = pos, speed = 1, force = "enemy", source = source }
end

local function emerge_fx(c, x, y, big)
    local spec = KINDS[c.kind]
    if spec.emerge and c.watched then
        c.surface.create_entity { name = big and spec.emerge or (spec.emerge_small or spec.emerge), position = { x, y } }
    end
end

-- spec.arch's rubble rim where the body breaks out or sinks in (open ground
-- only; beside a face the face sprites hide the hole). Watched crossings only.
local function lip(c, x, y, s)
    local a = KINDS[c.kind].arch
    if not (a and a.lip_front and c.watched and helpers.is_valid_sprite_path(a.lip_front)) then return end
    if c.near and c.near[math.floor(s / STEP + 0.5) + 1] then return end
    c.lips = c.lips or {}
    local pos = { x, y }
    if a.lip_back then
        c.lips[#c.lips + 1] = rendering.draw_sprite { sprite = a.lip_back, surface = c.surface, target = pos, render_layer = "lower-object-above-shadow" }
    end
    c.lips[#c.lips + 1] = rendering.draw_sprite { sprite = a.lip_front, surface = c.surface, target = pos, render_layer = "higher-object-above" }
end

local function step_segments(c, tick)
    local spec = KINDS[c.kind]
    local surface = c.surface
    local head_pos
    local any = false
    for i, seg in ipairs(c.segs) do
        local s = c.s - c.offs[i]
        local vis = open_at(c, s)
        if vis then
            local x, y = at(c, s)
            local t = spec.types[c.types[i]]
            local pos = { x, y }
            if not seg.hb then
                seg.hb = surface.create_entity { name = spec.hitbox, position = pos, force = "enemy", create_build_effect_smoke = false }
                if seg.hb then
                    seg.hb.health = i == 1 and hitbox_health(c) or HITBOX_HEALTH
                    seg.expect = seg.hb.health
                    seg.dir = -1
                    if c.watched then seg_visuals(c, i, seg) end
                end
                if not seg.visible then
                    seg.visible = true
                    emerge_fx(c, x, y, i == 1)
                    if i == 1 and not c.emerged then
                        c.emerged = true
                        lip(c, x, y, s)
                        c.head_pos = { x = x, y = y }
                        play(c, "aggro", c.head_pos, 1)
                        c.next_idle = tick + 240
                    end
                end
            else
                seg.hb.teleport(pos)
            end
            if c.watched and seg.obj and (tick + i) % 3 == 0 then
                local dirs = t.dirs or 64
                local dir = math.floor(heading(c, s) * dirs + 0.5) % dirs
                if type(t.anim) == "table" then
                    local seq = pick(t.pose_seq, c.mood) or { 0 }
                    local pose = seq[(math.floor(tick / (t.pose_ticks or 6)) % #seq) + 1]
                    if pose ~= seg.pose then
                        seg.pose = pose
                        if seg.obj.valid then seg.obj.animation = anim_of(t, "anim", pose) end
                        if seg.glow and seg.glow.valid then seg.glow.animation = anim_of(t, "glow", pose) end
                        seg.dir = -1
                    end
                end
                if dir ~= seg.dir then
                    seg.dir = dir
                    if seg.obj.valid then seg.obj.animation_frame = dir end
                    if seg.glow and seg.glow.valid then seg.glow.animation_frame = dir end
                    if seg.shadow and seg.shadow.valid then
                        seg.shadow.animation_frame = math.floor(dir * (t.shadow_dirs or dirs) / dirs)
                    end
                end
                if spec.arch then
                    local h = arch_h(c, spec.arch, s)
                    if h ~= seg.h then
                        seg.h = h
                        local up, down, plume_at = lift_targets(t, seg, c.scales[i])
                        if seg.obj.valid then seg.obj.target = up end
                        if seg.glow and seg.glow.valid then seg.glow.target = up end
                        if seg.shadow and seg.shadow.valid then seg.shadow.target = down end
                        if seg.plume and seg.plume.valid then seg.plume.target = plume_at end
                    end
                end
                -- beside a face it draws under the face sprites (rising out
                -- from beneath them); in the open it draws over buildings
                if (tick + i) % LAYER_CHECK == 0 then
                    local near = c.near and c.near[math.floor(s / STEP + 0.5) + 1] or false
                    local layer = near and (spec.render_layer or "object") or (spec.open_layer or spec.render_layer or "object")
                    if seg.layer ~= layer then
                        seg.layer = layer
                        seg.obj.render_layer = layer
                        if seg.glow and seg.glow.valid then seg.glow.render_layer = layer end
                    end
                end
            end
            any = true
            if i == 1 then head_pos = { x = x, y = y } end
        elseif seg.visible then
            seg.visible = false
            local x, y = at(c, s)
            emerge_fx(c, x, y, i == 1)
            if i == 1 and c.emerged and not c.sank then
                c.sank = true
                lip(c, x, y, s)
                play(c, "rumble", { x = x, y = y }, 0.8)
            end
            seg_hide(c, seg)
        end
    end
    c.head_pos = head_pos or c.head_pos
    return any, head_pos
end

local function poll_health(c)
    local lost = 0
    for _, seg in pairs(c.segs) do
        local hb = seg.hb
        if hb then
            if not hb.valid then
                lost = lost + c.hp -- a hitbox died: the pool is spent
            else
                lost = lost + math.max(0, (seg.expect or hb.health) - hb.health)
            end
        end
    end
    if lost <= 0 then return end
    c.hp = c.hp - lost
    c.hunt_until = math.max(c.hunt_until, game.tick + 600)
    if c.hp <= 0 then
        c.hp = 0
        c.phase = "dying"
        c.die_k = 0
        return
    end
    for i, seg in pairs(c.segs) do
        if seg.hb and seg.hb.valid then
            seg.hb.health = i == 1 and hitbox_health(c) or HITBOX_HEALTH
            seg.expect = seg.hb.health
        end
    end
end

local function step_move(c, tick)
    local spec = KINDS[c.kind]
    if tick >= c.next_scan then scan(c, tick) end
    if not c.active then
        -- ghost: nobody near, nothing near; the path advances in big steps
        if tick % GHOST_STEP == c.id % GHOST_STEP then
            c.s = c.s + c.speed * (KINDS[c.kind].calm_speed or 1) * GHOST_STEP
            for _, seg in pairs(c.segs) do if seg.hb then seg_hide(c, seg) end end
            if tick % 150 == c.id % 150 then play(c, "rumble", c.emerged and c.exit or c.entry, 0.5) end
        end
    else
        c.s = c.s + c.speed * (c.mood == "hunt" and 1 or (spec.calm_speed or 1))
        -- nobody watching (only turrets near): hitboxes keep up every 4 ticks
        local any, head_pos
        if c.watched or tick % 4 == 0 then
            any, head_pos = step_segments(c, tick)
        else
            any, head_pos = c.any_visible, c.segs[1].hb and c.head_pos
        end
        c.any_visible = any
        if c.engaged and tick % POLL == 0 then poll_health(c) end
        if c.phase ~= "move" then return end
        if any then
            local hunting = c.mood == "hunt"
            -- bites: engine-side area damage from explosion prototypes
            if hunting and head_pos and spec.bite and tick % (spec.bite_every or 15) == 0 then
                local o = heading(c, c.s)
                local reach = spec.reach or 1.4
                strike(c, spec.bite, { head_pos.x + math.sin(o * 2 * math.pi) * reach, head_pos.y - math.cos(o * 2 * math.pi) * reach },
                    c.segs[1].hb)
            end
            if hunting and spec.crush and tick % (spec.crush_every or 10) == 0 then
                local n = #c.segs
                for _ = 1, n do
                    c.rr = c.rr % n + 1
                    local seg = c.segs[c.rr]
                    if c.rr > 1 and seg.hb and seg.hb.valid then
                        strike(c, spec.crush, seg.hb.position, seg.hb)
                        break
                    end
                end
            end
            if c.watched then
                if spec.drip and tick % (spec.drip_every or 20) == 0 then
                    local n = #c.segs
                    local k = (math.floor(tick / (spec.drip_every or 20)) * 7) % n + 1
                    local seg = c.segs[k]
                    if seg.hb and seg.hb.valid then
                        local p = seg.hb.position
                        c.surface.create_trivial_smoke { name = spec.drip, position = { p.x + (hash.roll(c.seed, tick, k, S_FX) - 0.5) * 1.2,
                            p.y + (hash.roll(c.seed, k, tick, S_FX) - 0.5) * 1.0 } }
                    end
                end
                if head_pos and spec.bloom then
                    if not (c.bloom and c.bloom.valid) and c.segs[1].hb and c.segs[1].hb.valid then
                        c.bloom = rendering.draw_sprite { sprite = spec.bloom, surface = c.surface, render_layer = "decals",
                            target = { entity = c.segs[1].hb, offset = { 0, 0 } }, visible = hunting, x_scale = 1.4, y_scale = 1.4 }
                    end
                    if c.bloom and c.bloom.valid and tick % 6 == 0 and hunting then
                        local o = heading(c, c.s)
                        c.bloom.target = { entity = c.segs[1].hb, offset = { math.sin(o * 2 * math.pi) * 2.2, -math.cos(o * 2 * math.pi) * 2.2 } }
                    end
                end
                if not hunting and head_pos and tick >= c.next_idle then
                    play(c, "idle", head_pos, 1)
                    c.next_idle = tick + 240 + math.floor(hash.roll(c.seed, tick, 3, S_FX) * 360)
                end
                if hunting and head_pos and tick >= c.next_aggro then
                    local agitated = spec.sounds and spec.sounds.agitated
                    play(c, agitated and "agitated" or "aggro", head_pos, 0.9)
                    c.next_aggro = tick + (agitated and 150 or 420) + math.floor(hash.roll(c.seed, tick, 4, S_FX) * (agitated and 120 or 300))
                end
                if tick % 55 == 0 then play(c, "move", head_pos or c.head_pos or c.entry, 1) end
            end
        elseif tick % 150 == 0 then
            play(c, "rumble", c.emerged and c.exit or c.entry, 0.6)
        end
    end
    if c.s - c.offs[#c.offs] > c.exit_s + 1 then
        cleanup(c)
        if spec.on_finish then spec.on_finish(c) end
    end
end

local function step_warn(c, tick)
    if tick == c.mid_rumble then play(c, "rumble", c.entry, 1) end
    if tick >= c.warn_until then
        c.phase = "move"
        c.next_scan = tick
        if KINDS[c.kind].emerge_warn then
            c.surface.create_entity { name = KINDS[c.kind].emerge_warn, position = c.entry }
        end
    end
end

-- ── death ──────────────────────────────────────────────────────────────────

-- A short sequence, head to tail, one visible segment every DIE_STEP ticks:
-- its glow flares white, it bursts (spec.burst explosion), its body is
-- tinted to cooled stone and left to fade.
local DIE_STEP = 5
local function step_dying(c, tick)
    local spec = KINDS[c.kind]
    if not c.die_list then
        c.die_list = {}
        for i, seg in ipairs(c.segs) do
            if seg.hb and seg.hb.valid then c.die_list[#c.die_list + 1] = i end
        end
        c.die_at = tick
        c.where = c.head_pos or c.entry
        play(c, "death", c.where, 1)
        destroy(c.bloom)
        if #c.die_list == 0 then
            cleanup(c)
            if spec.on_death then spec.on_death(c, c.surface, c.where) end
            return
        end
    end
    local k = math.floor((tick - c.die_at) / DIE_STEP) + 1
    if (tick - c.die_at) % DIE_STEP == 0 and k <= #c.die_list then
        local seg = c.segs[c.die_list[k]]
        if seg.hb and seg.hb.valid then
            local p = seg.hb.position
            if spec.burst then c.surface.create_entity { name = spec.burst, position = p } end
            if seg.glow and seg.glow.valid then seg.glow.color = spec.death_tint or { 1, 1, 1, 1 } end
            if seg.obj and seg.obj.valid then seg.obj.color = spec.husk_tint or { 0.45, 0.42, 0.4, 1 } end
            destroy(seg.plume); destroy(seg.light)
        end
    end
    if tick - c.die_at >= DIE_STEP * #c.die_list + 20 then
        for _, i in pairs(c.die_list) do
            local seg = c.segs[i]
            if seg.glow and seg.glow.valid then seg.glow.color = { 0.25, 0.08, 0.03, 1 } end
        end
        cleanup(c, spec.husk_ttl or 900)
        log("AWE crosser " .. c.kind .. " #" .. c.id .. " killed")
        if spec.on_death then spec.on_death(c, c.surface, c.where) end
    end
end

function crosser.kill(id)
    local c = st().active[id]
    if c then
        if c.phase == "move" then c.phase = "dying" else cleanup(c) end
    end
end

function crosser.stop(id)
    local c = st().active[id]
    if c then cleanup(c) end
end

function crosser.state(id)
    local c = st().active[id]
    if not c then return nil end
    local vis = 0
    for _, seg in pairs(c.segs) do if seg.hb then vis = vis + 1 end end
    return { phase = c.phase, mood = c.mood, watched = c.watched, engaged = c.engaged, active = c.active,
        visible = vis, hp = c.hp, max_hp = c.max_hp }
end

local function on_tick(ev)
    local s = storage.crosser
    if not (s and next(s.active)) then
        -- nothing out: switch the tick handler off (bus.wake turns it back on)
        if BUS then BUS.sleep("crosser") end
        return
    end
    local tick = ev.tick
    for id, c in pairs(s.active) do
        if not c.surface.valid then
            s.active[id] = nil
        elseif c.phase == "move" then
            step_move(c, tick)
        elseif c.phase == "warn" then
            step_warn(c, tick)
        elseif c.phase == "dying" then
            step_dying(c, tick)
        end
    end
end

function crosser.define(bus, kind, spec)
    KINDS[kind] = spec
    if not tick_registered then
        tick_registered = true
        BUS = bus
        bus.init(st)
        bus.tick(on_tick, "crosser")
    end
end

return crosser
