-- Fixes that must see every mod's prototypes, a host's rules included (a
-- host loads after AWE: it depends on it, if only optionally).
require("prototypes.damage_final")
require("prototypes.storm")
