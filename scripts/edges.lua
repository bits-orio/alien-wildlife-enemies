-- Where a group comes out of the land near a point: open tiles that touch
-- closed ones (with a host that has rock faces, the foot of the face), or,
-- in open country with no face nearby, the open tiles right around the
-- point (the host's emerge point already chose a spot out of sight).
local host = require("scripts.host")

local edges = {}

local FALLBACK_R = 2

local function ring(is_open, bx, by, r, want_edge)
    local out = {}
    for dx = -r, r do
        for dy = -r, r do
            local x, y = bx + dx, by + dy
            if dx * dx + dy * dy <= r * r and is_open(x, y) then
                local edge = not (is_open(x + 1, y) and is_open(x - 1, y) and is_open(x, y + 1) and is_open(x, y - 1))
                if edge or not want_edge then out[#out + 1] = { x = x + 0.5, y = y + 0.5 } end
            end
        end
    end
    return out
end

function edges.tiles(surface, p, r)
    local is_open = host.open_memo(surface)
    local bx, by = math.floor(p.x), math.floor(p.y)
    local out = ring(is_open, bx, by, r, true)
    if #out == 0 then out = ring(is_open, bx, by, math.min(r, FALLBACK_R), false) end
    return out
end

return edges
