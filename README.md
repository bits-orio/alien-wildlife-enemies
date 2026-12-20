# Alien Wildlife Enemies (AWE)

![One creature from each planet: the Magma Wyrm, the Mire Stalker, the Scrap Mimic and the Glacier Hulk](docs/images/banner.webp)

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

## The creatures

Every creature has a calm and a mad state. Mad ones glow hotter, attack and
move a little faster and carry an agitated voice; bosses sound a warning
before they break out. Each one has its own voice, made from real animal
calls slowed down to its size, and footsteps or wingbeats timed to its
animation.

Every picture below opens a short clip filmed in the game, with the game's
own sound: the creature calm, turning mad, attacking a base and dying.
Each clip is under 30 seconds and under 10 MB, small enough to post on
Discord.

### Vulcanus

The Magma Wyrm swims through the ground, breaks out after a
warning and burns lava red while it hunts. Cinder Mites come in waves and
Emberwings spit magma over your walls.

<p>
<a href="docs/clips/cindermite.mp4"><img src="docs/images/clip-cindermite.webp" width="32%" alt="Cinder Mite: watch the clip"></a>
<a href="docs/clips/emberwing.mp4"><img src="docs/images/clip-emberwing.webp" width="32%" alt="Emberwing: watch the clip"></a>
<a href="docs/clips/wyrm.mp4"><img src="docs/images/clip-wyrm.webp" width="32%" alt="Magma Wyrm: watch the clip"></a>
</p>

### Gleba

The five-legged Mire Stalker tramples what stands in its way; its
crown flickers hotter and puffs spores when it is mad. Mire Skitterers swarm,
Bloat Flies spit acid.

<p>
<a href="docs/clips/skitterer.mp4"><img src="docs/images/clip-skitterer.webp" width="32%" alt="Mire Skitterer: watch the clip"></a>
<a href="docs/clips/bloatfly.mp4"><img src="docs/images/clip-bloatfly.webp" width="32%" alt="Bloat Fly: watch the clip"></a>
<a href="docs/clips/stalker.mp4"><img src="docs/images/clip-stalker.webp" width="32%" alt="Mire Stalker: watch the clip"></a>
</p>

### Fulgora

The Scrap Mimic lies folded among the scrap heaps until
something comes close. Arc Wraiths drain your power and arc through your
poles; Scrap Skitters pour out of dying mimics.

<p>
<a href="docs/clips/scrapskitter.mp4"><img src="docs/images/clip-scrapskitter.webp" width="32%" alt="Scrap Skitter: watch the clip"></a>
<a href="docs/clips/wraith.mp4"><img src="docs/images/clip-wraith.webp" width="32%" alt="Arc Wraith: watch the clip"></a>
<a href="docs/clips/mimic.mp4"><img src="docs/images/clip-mimic.webp" width="32%" alt="Scrap Mimic: watch the clip"></a>
</p>

### Aquilo

The Glacier Hulk's ground-pound freezes machines for a few
seconds. Shard Harriers glide in over walls and Rime Crawlers bite with a
slowing chill. Calm creatures stay cool cyan; hunting ones turn violet and
magenta.

<p>
<a href="docs/clips/rimecrawler.mp4"><img src="docs/images/clip-rimecrawler.webp" width="32%" alt="Rime Crawler: watch the clip"></a>
<a href="docs/clips/shardharrier.mp4"><img src="docs/images/clip-shardharrier.webp" width="32%" alt="Shard Harrier: watch the clip"></a>
<a href="docs/clips/glacierhulk.mp4"><img src="docs/images/clip-glacierhulk.webp" width="32%" alt="Glacier Hulk: watch the clip"></a>
</p>

### Colour that changes with the angle

The shells are rendered with thin-film shading, so every one of the 16
directions shows a different sheen, and each planet has its own pattern:
rainbow obsidian on Vulcanus, jewel-beetle chitin on Gleba, holographic foil
on Fulgora, pearl and opal on Aquilo.

![A Cinder Mite in all 16 directions](docs/images/colour-shift.webp)

![A Mire Skitterer in all 16 directions](docs/images/colour-shift-skitterer.webp)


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
`how` = `"wall"` or `"ceiling"`, `find_pool(si, x, y, r)`, and
`sealed(si, x, y, what)`: floor the host has sealed, `what` = `"land"` (flyers
don't come down on it) or `"rise"` (nothing breaks out of the land there:
crossings like the Magma Wyrm and the Gleba walker, storm-born Arc Wraiths).
Without them AWE answers for open country (the surface's planet; creatures
come out at the foot of cliffs and rocks or out of sight, flyers from the
sky, nothing sealed). When the host has no place for a creature, it does not
come: it is never placed on top of its target.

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

## Credits

AWE is built on other people's work. Thank you to all of them.

- The creature voices, footsteps and wingbeats were generated for this mod with [MOSS-SoundEffect v2.0](https://huggingface.co/OpenMOSS-Team/MOSS-SoundEffect-v2.0) by OpenMOSS and MOSS AI, Apache License 2.0.
- The simplex noise is ported from [RedMew](https://github.com/Refactorio/RedMew), which took it from [lua-simplexnoise](https://github.com/thenumbernine/lua-simplexnoise) by Christopher E. Moore (thenumbernine), MIT License.
- The creatures started as the cave creatures of [Diggy](https://mods.factorio.com/mod/diggy), by the same author, and a few helper scripts are copied from it.
- Some icons, effects and fallback sounds are Factorio's and Space Age's own, loaded from the game; they belong to Wube Software.

All notices are in [CREDITS.md](CREDITS.md).
