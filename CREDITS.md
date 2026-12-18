# Credits and notices

Alien Wildlife Enemies (AWE) is licensed under the GNU General Public
License v3 (see LICENSE). It started as the cave creatures of Diggy
(bits-orio), the first mod to host it.

## Art

Every creature sprite, glow, shadow and effect sheet in `graphics/` was
rendered in Blender for this mod (Blender 5.3, Cycles); the modelling and
render scripts are in `dev/blender/`.

Some icons and effects (item icons, the demolisher fissure, scrap and acid
splash) are Factorio's and Space Age's own, loaded from the game and not
redistributed here; they belong to Wube Software.

## Sound

The creature voices, footsteps and wingbeats in `sound/` were generated for this mod on the author's
own machine with MOSS-SoundEffect v2.0 (OpenMOSS and MOSS AI; a 1.3B
text-to-sound diffusion model, released under the Apache License 2.0). Each
voice is a short real-animal call (lion, hawk, frog, rat and so on) from the
model, pitched and stretched like tape for the creature's size, layered with
one or two quiet foley sounds from the same model, given a sub layer for the
bosses and an outdoor reverb, then levelled to the loudness of vanilla biter
sounds. The footsteps (`step-*.ogg`) and wingbeats (`wing-*.ogg`) come from the same
model, cut and levelled against the vanilla biter steps. Only the generated audio ships here; no model files do.

The model card names Apache-2.0 as the licence (a permissive licence; it
puts no restriction on generated output and needs no attribution for it);
MOSS-SoundEffect is credited here as a courtesy.

Sounds a creature lacks fall back to vanilla Factorio sounds, which are not
redistributed here.

## Code

- `scripts/lib/simplex.lua`: 2D simplex noise ported from RedMew's
  `map_gen/shared/simplex_noise.lua` (GPL-3.0), itself from
  [lua-simplexnoise](https://github.com/thenumbernine/lua-simplexnoise),
  Copyright (c) 2019 Christopher E. Moore (thenumbernine), MIT License.
- `scripts/lib/hash.lua`, `scripts/lib/bus.lua`, `scripts/lib/eyes.lua`:
  copied from Diggy (same author, GPL-3.0).
