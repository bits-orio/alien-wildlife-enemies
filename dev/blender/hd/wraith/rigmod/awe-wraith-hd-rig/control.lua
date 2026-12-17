-- remote "awe-wraith-rig":
--   lineup(cx, cy)   old wraith, new calm, new mad, medium spitter, defender,
--                    tesla turret, all facing north, frozen, on open ground
--   clear(cx, cy)
local function lineup(cx, cy)
    local s = game.players[1].surface
    for _, e in pairs(s.find_entities_filtered { area = { { cx - 4, cy - 6 }, { cx + 24, cy + 6 } } }) do
        if e.valid and e.type ~= "character" then e.destroy() end
    end
    rendering.clear("awe-wraith-hd-rig")
    game.forces.enemy.set_cease_fire(game.forces.player, true)
    game.forces.player.set_cease_fire(game.forces.enemy, true)
    rendering.draw_animation { animation = "awe-old-wraith-0", target = { cx, cy }, surface = s, render_layer = "air-object",
        animation_speed = 1 }
    local function unit(name, x)
        local u = s.create_entity { name = name, position = { cx + x, cy }, force = "enemy" }
        if u and u.commandable then   -- hold still (LuaEntity.active is read-only for units)
            u.commandable.set_command { type = defines.command.stop, distraction = defines.distraction.none, ticks_to_wait = 60 * 600 }
        end
        return u
    end
    unit("awe-arc-wraith-calm", 3.5)
    unit("awe-arc-wraith", 7)
    unit("medium-spitter", 10.5)
    s.create_entity { name = "defender", position = { cx + 13.5, cy }, force = "player" }
    s.create_entity { name = "tesla-turret", position = { cx + 17.5, cy - 0.5 }, force = "player" }
    log("AWE_RIG lineup at " .. cx .. "," .. cy)
end
remote.add_interface("awe-wraith-rig", { lineup = lineup })
