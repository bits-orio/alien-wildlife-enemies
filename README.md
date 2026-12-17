# Alien Wildlife Enemies (AWE)

Twelve alien enemies for Factorio Space Age: a wave creature, a flyer and a
boss on each of Vulcanus, Gleba, Fulgora and Aquilo.

| planet | wave | flyer | boss |
|---|---|---|---|
| Vulcanus | Cinder Mite | Emberwing | Magma Wyrm |
| Gleba | Mire Skitterer | Bloat Fly | Mire Stalker |
| Fulgora | Scrap Skitter | Arc Wraith | Scrap Mimic |
| Aquilo | Rime Crawler | Shard Harrier | Glacier Hulk |

In a plain Space Age game AWE runs its own raids (map settings: frequency
and a per-planet switch) on bases near connected players, stronger with
evolution and local pollution. Vanilla enemies are left as they are.

Space Age is required for now. Nauvis creatures and a mode without Space
Age may come later; nothing in the host interface assumes either way.

Join the Discord: https://discord.gg/tWz4FT74pH

## Hosting AWE (for other mods)

A host mod customises where the creatures come from and what they leave
alone. Everything is optional; Diggy is one such host.

**Data stage.** One or more `mod-data` prototypes with
`data_type = "awe-host-rules"`, merged by AWE in data-final-fixes. Fields:
`protected_types`, `protected_names` (never damaged or targeted: trigger
target masks and resistances, no script), `unharmed_prefixes` (simple
entities immune to wildlife damage), `preferred_types` (what to wreck
first), `blocking_names` / `blocking_prefixes` (entities that close a tile:
rock faces the creatures come out of), `director = false` (the host runs
its own raids), `storm_wraiths` (lightning births Arc Wraiths). With no
protection at all, the masking pass never runs and walls take wildlife
damage like any other.

**Runtime, the host answers** (remote interface `awe-host`, every function
optional, surface indices not surfaces): `region(si, x, y)`,
`too_shallow(si, x, y)`, `emerge_point(si, {x, y}, how, min_r, max_r)` with
`how` = `"wall"` or `"ceiling"`, `find_pool(si, x, y, r)`. Without them AWE
answers for open country (the surface's planet; creatures come out at the
foot of cliffs and rocks or out of sight, flyers from the sky).

**Runtime, AWE answers** (remote interface `awe`):
`wave(region, si, x, y, size)`, `flyer(region, si, x, y, size)`,
`boss(region, si, x, y, tier)`, `has(region)`, `plan(intensity, evo, roll, region)`,
and `raid(region, si, x, y, plan)`, which runs a whole plan in one call
(a host's director should build the plan itself and make that one call;
`has` is fixed for a load, ask once).
Every creature prototype is named `awe-...`: spare that prefix from your
own hazards if they should not kill creatures.

Dev and filming functions: remote interface `awe-dev`
(`scripts/scenes/dev_remote.lua`).

## Development

`dev/` holds the shared test harness (`dev/harness.conf` is this repo's
part): `dev/run-tests.sh` (seam check, then the open-world test mod
`dev/mods/awe-test`), `dev/run-mp.sh` (join test with `dev/mods/awe-mp-world`),
`dev/run-gui.sh`. `HARNESS_ARG=idle HARNESS_TICKS=4000 dev/run-tests.sh`
profiles AWE with nothing out.
