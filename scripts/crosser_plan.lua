-- The path of a crossing (scripts/crosser.lua; the Gleba walker uses it too).
-- Near `position` it finds open ground and a heading along which the open
-- span is long enough, then lays a wiggling track that starts and ends
-- outside the open span, so the creature rises out of the land and sinks
-- back into it.
--
-- Where the land is closed (a host with rock faces, a void edge), the span
-- runs from face to face, and the far side of the entry face must be closed
-- for the body's length so nothing shows behind it. In open country (no
-- host with blocking entities) a side with no face within max_span gets a
-- virtual one: the creature burrows up out of the ground there and dives
-- back in on the far side.
--
--   plan.plan(surface, position, opts, body_len, spec) -> plan | nil
--     plan.px/py: track samples STEP apart; plan.open[i]: sample i shows;
--     plan.near[i]: sample i is beside closed land (draw under the faces);
--     entry/exit, entry_s/exit_s, center, orientation
local hash = require("scripts.lib.hash")
local host = require("scripts.host")

local plan = {}

local STEP = 0.5
plan.STEP = STEP
local S_ANGLE, S_PICK, S_WIGGLE, S_VIRTUAL = 7101, 7102, 7103, 7105
local VIRTUAL_MIN, VIRTUAL_MAX = 10, 22

local function find_open_near(is_open, p, r)
    local bx, by = math.floor(p.x), math.floor(p.y)
    if is_open(bx, by) then return { x = bx + 0.5, y = by + 0.5 } end
    local best, bd
    for dx = -r, r do
        for dy = -r, r do
            local d = dx * dx + dy * dy
            if d <= r * r and (not bd or d < bd) and is_open(bx + dx, by + dy) then
                best, bd = { x = bx + dx + 0.5, y = by + dy + 0.5 }, d
            end
        end
    end
    return best
end

local function ray(is_open, o, dx, dy, max)
    local d = 0
    while d <= max do
        if not is_open(o.x + dx * d, o.y + dy * d) then return d end
        d = d + STEP
    end
    return nil
end

local function open_between(is_open, o, dx, dy, from, to)
    local d = from + STEP
    while d <= to do
        if is_open(o.x + dx * d, o.y + dy * d) then return true end
        d = d + STEP
    end
    return false
end

-- One side of a heading: the distance to the face, or (open country) a
-- virtual face; `virtual` is true for the latter.
local function side(ctx, k, sign, dx, dy)
    local d = ray(ctx.is_open, ctx.o, sign * dx, sign * dy, ctx.max_span)
    if d then return d, false end
    if not ctx.virtual_ok then return nil end
    local span = math.min(ctx.max_span, VIRTUAL_MAX)
    return VIRTUAL_MIN + hash.roll(ctx.seed, k, sign, S_VIRTUAL) * (span - VIRTUAL_MIN), true
end

local function heading_candidate(ctx, k, a, step)
    local dx, dy = math.sin(a), -math.cos(a)
    local b, vb = side(ctx, k, -1, dx, dy)
    local f, vf = side(ctx, k, 1, dx, dy)
    if not (b and f) or b + f < ctx.min_span then return nil end
    if not vb and open_between(ctx.is_open, ctx.o, -dx, -dy, b, b + ctx.body_len + 2) then return nil end
    -- A host can seal the floor at the foot of a face: nothing rises out of
    -- it or sinks into it there (host.sealed "rise")
    if not vb and ctx.sealed(ctx.o.x - dx * (b - STEP), ctx.o.y - dy * (b - STEP)) then return nil end
    if not vf and ctx.sealed(ctx.o.x + dx * (f - STEP), ctx.o.y + dy * (f - STEP)) then return nil end
    local score = math.min(b + f, 32) - 0.15 * math.abs(b - f) + 3 * hash.roll(ctx.seed, k, 0, S_PICK)
    if ctx.orientation then score = score - 0.6 * math.abs(step) end
    return { score = score, a = a, dx = dx, dy = dy, b = b, f = f, vb = vb, vf = vf }
end

local function best_heading(ctx, opts)
    local a0 = opts.orientation and opts.orientation * 2 * math.pi
        or hash.roll(ctx.seed, math.floor(ctx.o.x), math.floor(ctx.o.y), S_ANGLE) * 2 * math.pi
    local tries = opts.strict and 1 or 24
    local best
    for k = 0, tries - 1 do
        local step = (k % 2 == 1) and (k + 1) / 2 or -k / 2
        local c = heading_candidate(ctx, k, a0 + step * (2 * math.pi / 24), step)
        if c and (not best or c.score > best.score) then best = c end
    end
    return best
end

-- The wiggling track, resampled every STEP tiles of its length.
local function track(ctx, best, spec)
    local lead = ctx.body_len + 3
    local sx, sy = ctx.o.x - best.dx * (best.b + lead), ctx.o.y - best.dy * (best.b + lead)
    local total = best.b + best.f + 2 * lead
    local nx, ny = -best.dy, best.dx
    local wig = spec.wiggle or { amp = 0.8, wave = 15 }
    local bow = (spec.bow or 2) * (hash.roll(ctx.seed, 1, 1, S_WIGGLE) * 2 - 1)
    local phase = hash.roll(ctx.seed, 2, 2, S_WIGGLE) * 2 * math.pi
    local dense = {}
    local nd = math.ceil(total / 0.25)
    for i = 0, nd do
        local t = i / nd
        local along = t * total
        local off = bow * math.sin(math.pi * t) + wig.amp * math.sin(2 * math.pi * along / wig.wave + phase)
        dense[#dense + 1] = { sx + best.dx * along + nx * off, sy + best.dy * along + ny * off }
    end
    local px, py = { dense[1][1] }, { dense[1][2] }
    local acc, want = 0, STEP
    for i = 2, #dense do
        local ax, ay, bx2, by2 = dense[i - 1][1], dense[i - 1][2], dense[i][1], dense[i][2]
        local seg = math.sqrt((bx2 - ax) ^ 2 + (by2 - ay) ^ 2)
        while acc + seg >= want do
            local f = (want - acc) / seg
            px[#px + 1] = ax + (bx2 - ax) * f
            py[#py + 1] = ay + (by2 - ay) * f
            want = want + STEP
        end
        acc = acc + seg
    end
    return px, py, lead
end

-- Which samples show: open ground, and inside a virtual face's window.
local function open_mask(ctx, best, px, py, lead)
    local lo = best.vb and lead or -math.huge
    local hi = best.vf and (lead + best.b + best.f) or math.huge
    local m, first, last = {}, nil, nil
    for i = 1, #px do
        local along = (i - 1) * STEP
        if along >= lo and along <= hi and ctx.is_open(px[i], py[i]) then
            m[i] = true
            first = first or i
            last = i
        end
    end
    return m, first, last
end

-- Shown samples with closed land within NEAR_R (a corner of the box): there
-- a segment draws under the face sprites, so it rises out from beneath them.
-- Decided once here; the crossing reads it from its record.
local NEAR_R = 1.3
local function near_mask(ctx, px, py, shown)
    local is_open, m = ctx.is_open, {}
    for i in pairs(shown) do
        local x, y = px[i], py[i]
        if not (is_open(x - NEAR_R, y - NEAR_R) and is_open(x + NEAR_R, y - NEAR_R)
                and is_open(x - NEAR_R, y + NEAR_R) and is_open(x + NEAR_R, y + NEAR_R)) then
            m[i] = true
        end
    end
    return m
end

function plan.plan(surface, position, opts, body_len, spec)
    opts = opts or {}
    spec = spec or {}
    local is_open = host.open_memo(surface)
    local o = find_open_near(is_open, position, 12)
    if not o then return nil end
    local ctx = {
        is_open = is_open, o = o, body_len = body_len, orientation = opts.orientation,
        seed = (surface.map_gen_settings.seed + (opts.salt or game.tick)) % 2147483647,
        min_span = spec.min_span or 8, max_span = spec.max_span or 44,
        virtual_ok = #host.blocking_names() == 0,
        sealed = function(x, y) return host.sealed(surface, x, y, "rise") end,
    }
    local best = best_heading(ctx, opts)
    if not best then return nil end
    local px, py, lead = track(ctx, best, spec)
    local mask, first, last = open_mask(ctx, best, px, py, lead)
    if not first then return nil end
    return {
        px = px, py = py, n = #px, open = mask, near = near_mask(ctx, px, py, mask),
        entry_s = (first - 1) * STEP, exit_s = (last - 1) * STEP,
        entry = { x = px[first], y = py[first] }, exit = { x = px[last], y = py[last] },
        center = o, orientation = (best.a / (2 * math.pi)) % 1,
    }
end

return plan
