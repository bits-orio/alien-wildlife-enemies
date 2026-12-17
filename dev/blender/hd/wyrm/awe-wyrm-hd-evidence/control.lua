-- Remote "awe-wyrm-hd" for the HD wyrm's stills (dev only):
--   pose(si, x, y, orient, mood, opts) -> objects drawn
--       a wyrm chain (intensity 2) laid out exactly as scripts/crosser.lua
--       draws one: per-segment scales and gaps, frame by heading, glow tint
--       by mood ("calm" | "hunt"), and the arch (heights from the wyrm's
--       spec.arch, as if it had broken out of the ground `emerged` tiles
--       behind the tail; colour 0.707 h up, shadow 1.02 h east), the rubble
--       rim at the hole. opts: old = true draws the pre-HD art, level;
--       emerged = tiles; curve = radians of bend over the body.
--   demolishers(si, x, y) -> small and medium demolisher, frozen, enemy force
--   clear()
local I = {}
local DIRS = 48
local TINT = { calm = { 0.85, 0.4, 0.09, 1 }, hunt = { 1, 0.1, 0.025, 1 } }
local ARCH = { rise = 3.2, sink = 0.55, hump = 0.8, cruise = 0.3, swim = 0.22, wave = 13 }

local function taper(k, n) local t = (k - 1) / math.max(1, n - 1); return 1.0 - 0.28 * t * t end
local function chain()
    local n, list = 8, { { "head", 0, 1.2 } }
    for k = 1, n do
        list[#list + 1] = { (k % 3 == 2) and "body-b" or "body-a", k == 1 and 2.5 or 1.62 * taper(k, n + 1), taper(k, n + 1) }
    end
    list[#list + 1] = { "tail", 1.45 * taper(n + 1, n + 1), taper(n + 1, n + 1) }
    return list
end
local function arch_h(d, s)
    local R = ARCH.rise
    local u = math.max(0, math.min(1, d / R))
    local h = -ARCH.sink + (ARCH.sink + ARCH.hump) * math.sin(u * math.pi / 2)
    if d > R then
        local v = math.min(1, (d - R) / R); v = v * v * (3 - 2 * v)
        h = h + (ARCH.cruise - ARCH.hump) * v + ARCH.swim * math.sin(2 * math.pi * s / ARCH.wave) * v
    end
    return h
end

local function keep(o) storage.objs = storage.objs or {}; storage.objs[#storage.objs + 1] = o; return o end

function I.clear()
    for _, o in pairs(storage.objs or {}) do if o.valid then o.destroy() end end
    storage.objs = {}
    for _, e in pairs(storage.ents or {}) do if e.valid then e.destroy() end end
    storage.ents = {}
end

function I.pose(si, x, y, orient, mood, opts)
    opts = opts or {}
    local surface = game.get_surface(si)
    local old = opts.old
    local pre = old and "awe-wyrm-old-" or "awe-wyrm-"
    local emerged = opts.emerged or 1.0
    local curve = opts.curve or 0.35
    local list = chain()
    local acc, offs = 0, {}
    for i, e in ipairs(list) do acc = acc + e[2]; offs[i] = acc end
    local L = offs[#offs]
    -- path: from the head backwards, heading bends by `curve` over the body
    local pts = {}
    local px, py, a = x, y, orient * 2 * math.pi
    local step, s = 0.1, 0
    pts[0] = { px, py, a }
    for k = 1, math.ceil((L + 1) / step) do
        local t = k * step / L
        local aa = a + curve * math.sin(t * math.pi)
        px = px - math.sin(aa) * step; py = py + math.cos(aa) * step
        pts[k] = { px, py, aa }
    end
    local north = math.cos(a) > 0.3
    local n = 0
    for i, e in ipairs(list) do
        local part, sc = e[1], e[3]
        local p = pts[math.min(#pts, math.floor(offs[i] / step + 0.5))]
        local dir = math.floor(((p[3] / (2 * math.pi)) % 1) * DIRS + 0.5) % DIRS
        local h = old and 0 or arch_h(L + emerged - offs[i], offs[i])
        local hb = { p[1], p[2] }
        local up = { p[1], p[2] - 0.7071 * h }
        local anim = part == "head" and (old and pre .. "head" or pre .. "head-" .. (mood == "hunt" and "1" or "0")) or pre .. part
        local glow = part == "head" and (old and pre .. "head-glow" or pre .. "head-" .. (mood == "hunt" and "1" or "0") .. "-glow") or pre .. part .. "-glow"
        keep(rendering.draw_animation { animation = pre .. part .. "-shadow", surface = surface, target = { hb[1] + 1.02 * math.max(0, h), hb[2] },
            animation_speed = 0, animation_frame = old and math.floor(dir / 2) or math.floor(dir / 2), render_layer = "lower-object", x_scale = sc, y_scale = sc })
        local o = keep(rendering.draw_animation { animation = anim, surface = surface, target = up, animation_speed = 0,
            animation_frame = dir, render_layer = "higher-object-under", x_scale = sc, y_scale = sc })
        local g = keep(rendering.draw_animation { animation = glow, surface = surface, target = up, animation_speed = 0,
            animation_frame = dir, render_layer = "higher-object-under", x_scale = sc, y_scale = sc, tint = TINT[mood or "calm"] })
        if not north then g.move_to_back(); o.move_to_back() end
        n = n + 3
    end
    if not old and opts.lip ~= false and helpers.is_valid_sprite_path("awe-wyrm-lip-front") then
        local tail = pts[math.min(#pts, math.floor((L + emerged) / step + 0.5))]
        keep(rendering.draw_sprite { sprite = "awe-wyrm-lip-back", surface = surface, target = { tail[1], tail[2] }, render_layer = "lower-object-above-shadow" })
        keep(rendering.draw_sprite { sprite = "awe-wyrm-lip-front", surface = surface, target = { tail[1], tail[2] }, render_layer = "higher-object-above" })
        n = n + 2
    end
    return n
end

function I.demolishers(si, x, y)
    local surface = game.get_surface(si)
    storage.ents = storage.ents or {}
    local out = {}
    for _, d in pairs({ { "small-demolisher", -14, 14 }, { "medium-demolisher", 15, 7 } }) do
        local pos = surface.find_non_colliding_position(d[1], { x + d[2], y + d[3] }, 12, 0.5) or { x + d[2], y + d[3] }
        local e = surface.create_entity { name = d[1], position = pos, force = "enemy", direction = defines.direction.east }
        out[#out + 1] = d[1] .. "=" .. tostring(e and e.valid)
        if e then storage.ents[#storage.ents + 1] = e end
    end
    -- let them surface and settle, then freeze them for the stills
    storage.freeze_at = game.tick + 150
    log("WYRM_EV demolishers made " .. table.concat(out, " "))
    return out
end

-- shots(n, every, prefix, zoom): n screenshots of the player's view, one
-- every `every` ticks from the next tick (script-output/<prefix>-<k>.png),
-- each logged with the wyrm's state (the arch in motion, frame-exact)
function I.shots(n, every, prefix, zoom)
    storage.shots = { n = n, every = every, prefix = prefix, zoom = zoom or 1, k = 0, at = game.tick + 1 }
end
script.on_event(defines.events.on_tick, function(e)
    if storage.freeze_at and e.tick >= storage.freeze_at then
        for _, en in pairs(storage.ents or {}) do if en.valid then en.disabled_by_script = true end end
        storage.freeze_at = nil
    end
    local s = storage.shots
    if not (s and e.tick >= s.at) then return end
    s.k = s.k + 1
    local p = game.players[1]
    game.take_screenshot { player = p, position = p.position, resolution = { 1920, 1088 }, zoom = s.zoom, path = s.prefix .. "-" .. s.k .. ".png",
        daytime = 0, hide_clouds = true, hide_fog = true, force_render = true, show_entity_info = true }
    log("WYRM_EV " .. s.prefix .. " " .. s.k .. " tick " .. e.tick .. " " .. serpent.line(remote.call("awe-dev", "wyrm_state")))
    s.at = e.tick + s.every
    if s.k >= s.n then storage.shots = nil end
end)

remote.add_interface("awe-wyrm-hd", I)
