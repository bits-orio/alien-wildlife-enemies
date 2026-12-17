# Detail method: sprites at vanilla quality (from the Cinder Mite pilot)

Written while the pilot runs, so the other creatures can borrow from it as it
grows. Sources: `dev/blender/hd/cinder-mite/`:
- `mite.py`: the model, its materials and its animation;
- `detail.py`: the shared rig and helpers (copy it, don't import across creature folders);
- `lineup.py`: the side-by-side check against vanilla biters.

Status markers: **[measured]** = numbers taken from vanilla files;
**[works]** = tried and kept; **[pitfall]** = tried and dropped.

## 1. Camera and lighting matched to vanilla [measured]

### Camera: 45 deg orthographic, NO vertical stretch

A round pipe has the same thickness whichever way it runs only under a
plain orthographic camera. With the x1.414 vertical stretch that every
family pipeline applied (ccommon.camera + cpost.load, acommon/apost,
gcommon/post, fl_lib, wyrm), an east-west pipe comes out 1.41x thicker.

| test | east-west cylinder, height on screen | north-south cylinder, width | ratio |
|---|---|---|---|
| vanilla `pipe-straight-horizontal` / `-vertical` | 41 px | 39 px | 1.05 |
| our family pipeline (ccommon camera + cpost.load), 0.6-tile cylinders | 54 px | 38 px | 1.41 |

The steel chest's square top face is drawn 36 px deep for about 58 px
wide, and the land-mine disk is 58×46. Both fit a plain orthographic camera
at about 45 deg.

**Rule:** a 45 deg orthographic camera with square pixels, and raw frames
scaled **uniformly** to the sheet resolution. A point at height z shows
0.707·z up, and ground depth is also ×0.707, as in vanilla art.
`hdpost.load` does this:
- `H = h / sqrt 2 · fpx`;
- origin `oy = H/2 + cy / sqrt 2 · fpx`.

The family pipelines drew every creature 1.41x too tall: eggs standing on
end, flat cut-outs.

### Sun

Method: cut every direction of `__base__/graphics/entity/biter/biter-run-*`
and `spitter/spitter-run-*` (frame 0) and their `-shadow` sheets. Use the
`shift` values from the `.lua` files next to the PNGs to put colour and shadow
into one coordinate frame (`hd/cinder-mite/measure_vanilla.py`).

| quantity | biter | spitter |
|---|---|---|
| shadow centroid minus body centroid (tiles, x east, y south) | (1.14, 0.79) | (0.70, 0.47) |
| ratio x / y | 1.44 | 1.48 |
| shadow bottom edge vs lowest colour pixel | +9 px @64/tile (head overhang) | similar |
| shadow edge, 20 % to 80 % alpha | 1.14 px @64/tile | 1.36 px |
| shadow alpha inside | 0.94 | 0.95 |
| luminance gradient over the body (screen angle) | 128 deg (upper left) | 138 deg |

What it means:
- **Projection.** In the plain orthographic projection, a body point at
  height z shows 0.707·z up. Its shadow lands kx·z east and ky·z south,
  which on screen is ky·0.707·z down. So shadow minus body is
  z·(kx, 0.707·(1 + ky)).
- **Direction.** Shadow bottom ≈ feet, so ky ≈ 0. Then kx = 1.44 × 0.707
  = 1.02: the shadow falls **due east, 1.02 tiles per tile of height**, and
  the light comes **from the west at atan(1/1.02) = 44.4 deg elevation**.
  Blender vector *to* the light: `(-1.02, 0, 1)`, normalised. (The first
  version of this file said 34.8 deg; that assumed the stretched
  projection.)
- **Softness.** The edges are near-hard: a sun angle of about 2 deg
  (Cycles `angle`). The shadow sheet's alpha must reach about 1.0 inside,
  because the engine applies the shadow opacity itself.
- **Fill.** The upper-left luminance gradient is the key from the west plus
  a sky that lights the tops. Use a dim neutral sky (world colour about
  0.72 grey, strength about 0.28) and a key of about 5 (Standard view
  transform).
- **Rim.** Add a faint cool rim sun from behind on the right (toward
  `(0.75, 0.55, 0.38)`, energy 0.9), so the shadow-side silhouette
  separates from dark ground. Leave it out of the shadow pass.

`detail.py: vanilla_rig()` builds this. `apply_pass_lights()` keeps only the
key light in the shadow pass, so the shadow catcher records a crisp cast
shadow and not sky occlusion.

## 2. Resolution [measured]

On-screen size = sheet px × `scale`, at 32 px per tile at zoom 1. So
**sheet px per tile × scale = 32**.

| vanilla sprite | sheet px per tile | scale | sheet px per screen px at zoom 1 |
|---|---|---|---|
| buildings, HR | 64 | 0.5 | 2 |
| big biter (frame 398×310) | 64 | 0.5 | 2 |
| medium biter (same sheet) | 64 | 0.35 | 2.9 |
| small biter (same sheet) | 64 | 0.25 | 4 |

The small biter, the size class of a wave creature, therefore carries **4
sheet pixels per screen pixel at zoom 1**: 128 px per tile at scale 0.25.
That is part of why it looks crisp at zoom 2 and in close-ups.

The old mite's colour was 64 px/tile at scale 0.5 (2x). Its glow ran at 48
to 64 px/tile and its shadow and calm glow at **16 px/tile, scale 2**
(stair-stepped edges).

**Rule for the HD round:** `px_per_tile × scale = 32` on every layer. Colour
at 128 px/tile (scale 0.25), the same density as the small biter. Glow and
shadow at no less than 64 px/tile (scale 0.5): both are soft or additive, so
2x supersampling is invisible next to 4x, and it halves their memory.

Render raw at 2x the sheet density (256 px per tile for 128 px per tile
sheets) and downsample uniformly with Lanczos (see section 1: never stretch).

## 3. Modelling: what reads at sprite size [works / pitfall]

The mite's body is about 60×40 px at 64 px/tile. Readability comes from big
forms with their own shading, then 1 to 2 px seams, then fine texture, in
that order.

- [works] **Plates as real shells, not painted lines.** `detail.shell()`:
  an open parametric patch, then Solidify (0.012 to 0.014 units), then Bevel
  (0.004 to 0.005, limited by angle). The bevel catches the key light as a
  1 px highlight line, and the overlap casts a real 1 to 2 px shadow seam.
  The per-vertex `edge` attribute (distance to the patch border along the
  surface) drives chips, temper tint and the obsidian lip in the materials.
- [works] **Roof-tile segments.** Each abdominal tergite's radius rises from
  its tucked front to a rolled lip at the rear:
  `m = 1 + 0.10·tl^0.8 − 0.025·smoothstep(0.88, 1, tl)`. The lip is then the
  highest point and steps down onto the next segment: a lit rim, a shadowed
  seam, and the molten strip in it.
- [pitfall] A bulge in the middle of each band (`sin(pi·tl)`) buries the lip
  of the band in front: the segments vanish.
- [works] **Equal arc-length bands.** Place segment borders at equal angles
  from the front pole, `t = (1 − cos(pi·q)) / 2`, not at equal t. Equal t
  squeezes the rear segments to nothing on a round abdomen.
- [works] **Plated thorax.** Four shells: front, rear (lifted 0.012 behind
  the front plate's lip) and two lateral plates (dropped 0.016). A medial
  keel and cervical grooves are in the height function.
- [pitfall] **Crust cracks at cobble scale.** Voronoi cells at about 8 px on
  screen, the size of a segment, read as a rock ball and drown the segments.
  Cracks must be at least 3x finer than the plates, with displacement of
  0.003 or less.
- [works] **Legs.** One sweep per leg, with pinched gaps at the joints
  (radius × 0.55), a knob after each joint, an arched knee (high, at 46 % of
  the reach) and thin tarsi. Straight legs read as pillars from the front
  directions.

## 4. Materials [works]

- **Albedo high enough for the key light to model the form.** Black glass at
  0.01 linear albedo shows only its specular: a glossy blob. Use obsidian at
  sRGB #1d1b21 to #2c2932, with frosty chips at #77767c. The lava crust is
  #342d28 to #73665a, with ash #6d6760 on up-facing noise patches.
- **Cavity.** An AO node (distance 0.03 to 0.035) darkens crevices and puts
  ash on up-facing cavities.
- **Roughness variation.** Glass 0.16 to 0.34 by noise, chips 0.62, dust
  0.92, crust 0.62 to 0.86, the glass lip of a crust plate 0.14.
- **Thin film as an accent.** `detail.film_masked()` sets the thickness to
  mask × (250 to 370 nm). The mask is "clean glass": zero on chips, dust and
  crust. Where it fades, the film passes through 40 to 150 nm, the range of
  real oxide temper colours, so soft mask edges tint themselves straw, bronze
  and blue. The crust carries no film at all; its glass lips do.
- **Edge wear.** Plate borders (`edge` < about 0.02 units) get noisy chips
  (lighter, rougher, bump down) and a painted temper band. The crust
  tergites' lips get a worn lighter top (#8a8078) on up-facing noise.

## 5. Looking 3D (the user: "they look quite 2D ... soft and SD")

What fixed it for the mite, in order of effect:
1. **No vertical stretch** (section 1). On its own it turns cut-outs back
   into bodies.
2. **Forms that overlap and shadow each other.** Roof-tile tergites, plates
   over plates, legs arching over the body: each overlap casts a real 1 to
   2 px shadow line in Cycles.
3. **Albedo mid-dark, not black.** Keep the key/sky ratio at about 5 : 0.28,
   so every form has a lit side, a core shadow and a shadow side.
4. **Squint test.** Convert the vanilla-comparison frame to greyscale. The
   mite's bands, thorax plates and legs must separate by value alone, as the
   biter's do. Emission is the trap: keep the colour pass's own emission low
   (GLOW 0.2) and let the additive glow sheets add the heat, so the lava
   seams don't flatten the crust's shading.
5. **The ground shadow offset east** by the height (section 1), and a
   faint rim on the shadow side.

## 5b. Crisp, not soft; textures that feel 3D (review 2) [works]

The user on review 1: "the textures don't feel crisp and 3D enough. They
still kind of feel dull and smooth." What fixed it, in order of effect:

1. **True displacement, not bump.** Cycles adaptive subdivision (Blender
   5.3: on the Subdivision modifier, `use_adaptive_subdivision`, pixel
   space, about 1.5 raw px; `detail.adaptive()`). Put it last in the stack,
   after Solidify and Bevel. The material's Displacement output
   (`detail.displace()`, method BOTH) then becomes micro-geometry: vesicle
   pits, chipped flakes, hairline cracks and leg rings cast their own tiny
   shadows under the raking key light. Keep only what is finer than a
   micro-polygon in the Normal bump (grain, scratches). Displacement sizes
   that read at 128 px per tile (units before the 1.85 root scale):
   - pits 0.0035;
   - chips 0.0024;
   - hairline cracks 0.0014;
   - leg rings 0.0007.
2. **Geometry relief in the mesh itself for the large and medium scales.**
   The crust plates come from two voronoi layers (11 and 26 per unit; the
   finer one only in noise-chosen regions, so cell sizes vary). Each plate is
   raised or sunken and tilted on its own, with V-cracks between plates and
   upturned rims just inside each crack. 260×72 grid per tergite.
   **[pitfall]** Fade each plate's tilt and height to zero at its crack
   (`smoothstep(0, 0.007, crack)`). Otherwise neighbouring plates meet in
   cliffs, and Solidify with `use_even_offset` throws spikes across the
   frame. Use `use_even_offset = False` on displaced shells.
3. **Contrast, wide value range.** Near-black soot in every cavity
   (`ao_dirt` to (0.0018, 0.0015, 0.0015), amount 0.95+). Pale ash and
   fresh-chip colours on convex edges, from an AO node in *inside* mode
   (`detail.convex()`; Pointiness is too coarse on these meshes). Roughness
   swings from 0.07 (polished plate borders) through 0.1 to 0.34 (glass,
   smudge noise) up to 0.9+ (dust, pits). Check the greyscale frame: it
   should run from black cavities to bright bevel lines.
4. **Legs are not tubes.**
   - A ridged cross-section: six sharp-crested longitudinal ridges, 30
     sides.
   - Annular rings on the leg's own length coordinate, broken up by noise.
   - Ash packed into the joint gaps with a black core; chipped ridges and
     segment ends; polished ridges and dusty valleys.
   - 7 glass spines per leg along femur and tibia, merged into the leg mesh
     (`detail.merge_meshes`).
   - Texture coordinates come from per-vertex attributes (length along,
     cos and sin around), so the texture does not swim when the leg mesh is
     rebuilt each frame. Object coordinates swim.
5. **Glass plates.** Conchoidal ripples from voronoi strike points (only
   some points, faded, broken up; strong regular rings read as a fingerprint
   or contour map). Long, nearly straight scratches: noise stretched
   ×80 on one axis and thresholded to hairlines. Chips as a sharp step down
   with a polished, bright border. Small three-segment bevels (0.0028 to
   0.003).
6. **Render and downscale.**
   - Raw at 3x the sheet density (384 px per tile).
   - Pixel filter 1.0.
   - Adaptive threshold 0.008; 384 samples for colour.
   - OIDN with albedo and normal guides, prefilter Accurate (no smear at
     that sample count; check a 100 % crop).
   - Lanczos downscale, then a light unsharp mask (radius 0.6, 70 %,
     threshold 1) on premultiplied colour, so the transparent border does
     not halo (`hdpost.sharpen`).

Check with `compare_rounds.py`: before, after and the vanilla small biter,
at 128 px per tile, shown at 2x nearest-neighbour. At 2x the vanilla biter
is softer than it looks in game. Match its density of small, high-contrast
detail, then exceed it.

## 5c. Bright colour, never grey (colour round) [works]

The user: "wherever you see grey colour in the textures, that's a no-go."
What the mite did:

- **Palettes as data.** `mite.py` keeps every surface colour in a
  `PALETTES` dict (A, B, C), chosen with `MITE_PALETTE=A`. A colour round
  is then three renders of the same model, not three edits.
- **Every base colour is hued, even "black".**
  - Obsidian becomes oxblood-garnet (A), petrol teal (B) or indigo-violet
    (C). The old #1d1b21 read as charcoal.
  - Chips, which used to be frosty grey, become gold, copper or straw.
  - Crust becomes terracotta to ochre (A), sulphur-ochre (B) or bronze (C).
  - Ash becomes sulphur-ochre.
  - Cavity soot is a very dark colour of the palette (#1a0604, deep maroon),
    not neutral black.
- **Hard-coded greys hide in the code.** Joint cores, claw tips, pit
  floors and the core's dark base were literal `(0.01, 0.01, 0.01)`-style
  tuples. Grep for small equal-channel tuples and route them through the
  palette.
- **Measure it** (`palettes.py`):
  - the median HSV saturation of lit body pixels (alpha > 0.9, V > 0.15,
    calm-glow alpha < 0.04, so the lava doesn't count);
  - the share of near-grey body pixels (S < 0.15, V > 0.06);
  - the vanilla small biter measured the same way (masks tinted as the
    engine does).

## 5d. Production (the mite's numbers) [works]

- **Split by pass, not by direction.** One Blender process per anim for
  colour (`mite.py -- <raw> run 256 color`) and one for glow, calm glow and
  shadow. Each holds its own `dev/hd-slot.sh gpu` slot, so the cheap passes
  don't wait behind the expensive one.
- **Render glow and shadow at their own density.** Set
  `resolution_percentage = 34`, so the raw is about 130 px per tile for a
  64 px per tile sheet, and write `canvas-<pass>.txt` with that raw px per
  tile. `cpost/hdpost.canvas()` reads it per pass, and the glow blur radius
  scales with it. Adaptive dicing follows the lower resolution, so these
  passes cost a fraction of colour.
- **Mite totals.** 16 directions × (run 6 + attack 5 + death 5) = 256
  frames per pass: 256 colour + 256 glow + 96 calm glow + 256 shadow = 864
  renders. Colour frames are 320×270 (run) at 128 px per tile.
- **Video memory**, measured as sheet pixels × 4: 147.6 MB new (colour
  88.5, glow 23.2, calm glow 7.0, shadow 22.1, heat haze 6.9) against 60.7 MB
  old.
- **Effects layers count too.** The mad twin's heat haze was 48 px at scale
  1.4 (about 21 px per tile). `haze_hd.py` redraws it at 134 px, scale 0.5.
- **[pitfall] Mutating a shared sprite table.** Merging HD entries into
  `require("prototypes.cinder_sprites")` changes the cached table for every
  later `require` in the data stage. A dev mod that wanted the *old* sheets
  got the new ones and failed to load. Give such a mod a frozen copy (the
  mite's rig uses `old_mite_sprites.lua`).
- **[pitfall] Sheet cleanup patterns.** `build_hd.py` clears
  `graphics/hd/<creature>/mite-*` before writing. Its first version also
  deleted the separately generated haze sheet.
- **In-game evidence.** `dev/mods/awe-mite-hd` provides the `lineup`,
  `shoot` and `clip_prep` / `clip_go` remote calls. Hide the GUI through
  `game_view_settings` and park the cursor on bare ground on the private
  display, so the clip has no tooltips, tips or console lines.

## 6. Checking: compare at game size, not raw size

`lineup.py <raw_dir> <out.png> run:2:0,run:6:0 <zoom> [glow|-] [px_per_tile]` puts a frame
(colour + glow + shadow) beside the vanilla small and medium biter facing the
same way, tinted with their masks, at true on-screen size (zoom 2, here
enlarged ×2). Judge there. Raw close-ups flatter fine texture that vanishes
in game, and hide seams that are too faint.

## 7. Pitfalls so far

- `ccommon.NB.mix` is RGBA-only: a float second argument raises. Mix
  scalars with `a + fac·(c − a)` math nodes (`smix` in mite.py).
- `ccommon.NB.maprange` takes only float bounds, not sockets: use
  divide/subtract math for a knob-driven range.
- `ccommon.set_pass` resets lights by the names `sun` and `fill`. The HD
  rig's lights are called `key` and `bounce`; call
  `detail.apply_pass_lights()` right after it.
- Run Blender with `sys.dont_write_bytecode = True` when importing the
  family's `ccommon`: its `__pycache__` is tracked in git.

## 8. Measuring vanilla yourself

See `measure_vanilla.py` in `hd/cinder-mite/` (biter and spitter; point it
at another `__base__` or `__space-age__` sheet the same way).
