# Credits and notices

Alien Wildlife Enemies (AWE) is licensed under the GNU General Public
License v3 (see LICENSE). It started as the cave creatures of Diggy
(bits-orio), the first mod to host it.

## Art

Every creature sprite, glow, shadow and effect sheet in `graphics/` was
rendered in Blender for this mod (Blender 5.3, Cycles); the modelling and
render scripts are in `dev/blender/`.

## Sound

The creature voices in `sound/` were generated for this mod on the author's
own machine with Stable Audio 3 small-sfx (Stability AI; its text encoder is
Google's T5Gemma), then edited, looped and levelled by hand. Only the
generated audio ships here; no model files do.

Under the Stability AI Community License (5 July 2024) the outputs belong to
the person who generated them and are not "Derivative Works" of the model, so
its distribution and attribution clauses (which cover the model itself) do
not apply to these files. The Gemma Terms of Use (section 3.3) likewise claim
no rights in outputs. Both still ask that outputs are used lawfully and
within their acceptable-use policies, and not used to train other AI models.

Sounds a creature lacks fall back to vanilla Factorio sounds, which are not
redistributed here.

## Code

- `scripts/lib/simplex.lua`: 2D simplex noise ported from RedMew's
  `map_gen/shared/simplex_noise.lua` (GPL-3.0), itself from
  github.com/thenumbernine/lua-simplexnoise.
- `scripts/lib/hash.lua`, `scripts/lib/bus.lua`, `scripts/lib/eyes.lua`:
  copied from Diggy (same author, GPL-3.0).
