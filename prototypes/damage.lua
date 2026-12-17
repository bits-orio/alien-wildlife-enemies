-- The wildlife's damage type. Every creature deals "awe-wildlife" damage:
-- unit attacks, the streams, projectiles and explosions they create, and
-- scripted hits. Hosts can make their own structures immune through their
-- rules (prototypes/damage_final.lua); in a plain game it hurts like any
-- other enemy's bite.
--
-- Scripts: entity.damage(amount, "enemy", "awe-wildlife", cause)
-- Prototypes: damage = { amount = n, type = "awe-wildlife" }
data:extend({ { type = "damage-type", name = "awe-wildlife" } })
