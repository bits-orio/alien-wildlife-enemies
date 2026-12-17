-- Where the connected players are, for modules that only draw, play or act
-- near players (the director's raids). Rebuilt at
-- most every 30 ticks: "is anyone looking" needs no tick precision, and
-- reading players allocates (game.connected_players makes a new table of
-- player objects per read; garbage costs CPU too).
--
-- Kept in storage, not in a Lua local: what modules draw from it changes
-- render objects, which are game state, so every client (one joining
-- mid-window included) must see the same snapshot or the game desyncs.
local eyes = {}

local PERIOD = 30

-- { {si = surface_index, x = x, y = y, player = LuaPlayer}, ... }
-- (a player may have left since: check player.valid before using it)
function eyes.list()
    local s = storage.eyes
    local tick = game.tick
    if not s then
        s = { tick = -PERIOD, list = {} }
        storage.eyes = s
    end
    if tick - s.tick >= PERIOD or tick < s.tick then
        s.tick = tick
        local list, n = s.list, 0
        for _, p in pairs(game.connected_players) do
            local pos = p.position
            n = n + 1
            local e = list[n]
            if not e then
                e = {}
                list[n] = e
            end
            e.si, e.x, e.y, e.player = p.surface_index, pos.x, pos.y, p
        end
        for i = #list, n + 1, -1 do list[i] = nil end
    end
    return s.list
end

-- Is (x, y) on surface si within r tiles (box) of any connected player?
function eyes.near(si, x, y, r)
    for _, p in pairs(eyes.list()) do
        if p.si == si and math.abs(p.x - x) < r and math.abs(p.y - y) < r then return true end
    end
    return false
end

return eyes
