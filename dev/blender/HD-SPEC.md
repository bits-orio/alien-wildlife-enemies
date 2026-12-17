# Detail round: every creature at vanilla quality or better

The user, after comparing the creatures beside vanilla enemies: "the textures
of all the enemies are not as detailed as the original enemies we get in
Factorio." Then: "work on all the enemies together ... I want to make sure
all the enemies are redone and of extremely high quality, no matter how much
time it takes."

Twelve agents work at the same time, one per creature. This file is the
shared spec. The Cinder Mite pilot also writes `DETAIL-METHOD.md` here as it
learns; read it when it appears and borrow what works.

## What is wrong today (all creatures, to a varying degree)

- Built by script from simple primitives with procedural noise materials: no
  sculpted form, no bump or displacement, no edge wear, no cavity darkening,
  no roughness variation. They read as smooth glossy blobs.
- The thin-film sheen (round 6) covers whole surfaces and flattens the form.
- Several layers are drawn far below vanilla's pixel density: some sheets sit
  at scale 1 to 3, the old mite's shadow and calm glow at 16 px per tile.
  Edges look soft or stair-stepped (the Shard Harrier most of all).
- Lighting does not match vanilla's renders.

## The bar

Next to a vanilla enemy of similar size, at zoom 1 and 2, by day and at dusk,
yours must read as at least as detailed, as crisply lit and as solid. Vanilla
biters read as built objects: plates and segments, painted wear and dirt,
crisp edges, a clear light and shadow form. Match that information density,
then add this mod's identity on top. If you are unsure whether it holds up,
it does not: iterate.

## They must look strongly 3D (the user's feedback, added after the start)

"The models look quite 2D, in addition to looking soft and SD. They need to
be HD and very 3D looking. Especially the Magma Wyrm, that feels very 2D."

A sprite reads as 3D when the eye gets real volume cues. Make sure every one
of these is there, and check it on your vanilla comparison frame:
- Game camera (corrected by the pilot, measured): orthographic, 45 degrees
  down from horizontal, square pixels, and **no vertical stretch**. Every
  family's old pipeline (ccommon/cpost, acommon/apost, gcommon/post,
  fl_lib/fl3_lib, wyrm) stretched frames x1.414 vertically, which draws every
  creature 1.41x too tall against vanilla. Proof: a round pipe is equally
  thick in both directions in vanilla (41 px vs 39 px) but 54 vs 38 px through
  the old pipeline. Downscale raw frames by the same factor on both axes. A
  point z tiles up shows 0.707 z up on screen, and ground depth is also x0.707,
  exactly as in vanilla art; shifts and flyer heights use 0.707 z. On-screen
  width stays as it was; height drops to about 0.71 of the old sprite. The
  numbers are in DETAIL-METHOD.md section 1.
- Value range: a clear lit side, a clear shadow side and a core shadow
  between them on every major form. Keep albedo mid-dark enough that shading
  shows; glow, emission and sheen must not wash the shading out. Squint at
  the frame in greyscale: if it reads flat in grey, it is flat.
- Self-shadowing and occlusion: real cast shadows of legs, plates and
  segments onto the body, ambient occlusion in every joint and under every
  overhang, contact darkening where the creature meets the ground.
- Overlap: parts in front occlude parts behind (legs over the body, front
  segments over back ones, plates over plates), with a thin dark gap or
  shadow line at each overlap.
- Height: the body stands off the ground on its legs or rises in an arch; the
  ground shadow is offset from the body by that height (vanilla's shadow
  falls east, see the lighting line), not tucked under it.
- Specular and rim: tight specular highlights on curved plates and a faint
  rim on the shadow-side silhouette so the edge separates from dark ground.
- Silhouette: varied, with depth, not a flat cut-out shape; no outlines
  painted on.

Magma Wyrm specifically: its segments must be rounded 3D forms with real
height (domed basalt shells with visible flanks), each segment overlapping
and shadowing the next, the body arching up out of the ground where it
emerges and dips, the molten fissure a recessed groove with walls lit from
within, and a proper offset ground shadow under the arch. A chain of flat
discs lying on the floor is exactly what the user rejected.

## Crisp, not soft; textures that feel 3D (the user, repeated)

"For all the Blender work, remember I want crisp looking models, not soft.
And very high quality 3D feeling textures."

Crisp:
- No depth of field, no motion blur, no bloom or glare baked into the colour
  layer.
- Enough samples that the denoiser does not smear texture: render with
  denoising albedo and normal passes (OIDN prefilter "Accurate"), and check a
  100 % crop for mush. If texture detail disappears after denoising, raise
  samples rather than accept it.
- Downscale to sheet size with a sharp filter (Lanczos or area plus a light
  unsharp mask, radius under 1 px), never a soft bilinear.
- Hard edges where the material is hard: bevels small and bright, plate
  borders that catch a thin highlight; soft only where the material is soft
  (membranes, slime, glow).
- Check every review at true game scale and at 2x: edges must read sharp, the
  way vanilla biter plates do.

The user's verdict on the mite's first review: "The textures don't feel
crisp and 3D enough. They still kind of feel dull and smooth." So:
- Use real geometric relief (Cycles adaptive subdivision with true
  displacement, or modelled geometry) for rims, cracks, pits and ridges, so
  the light casts tiny shadows inside the texture. Bump alone reads flat.
- Wide value range: near-black cavities to bright chipped edges and ash on
  high points; roughness from polished to dusty so highlights sparkle.
- Compare a 2x crop against a vanilla biter at 2x: match its density of
  small, high-contrast detail.

Textures that feel 3D:
- Surface relief at three scales on every hard surface: large form (plates,
  segments), medium (cracks, ridges, pits, scales, rivets), fine (grain,
  pores, scratches). Each scale with real bump or displacement, so light
  rakes across it, not just colour.
- Ambient occlusion and cavity built into the material (pointiness / AO node)
  so crevices darken and ridges catch light.
- No smooth untextured tubes or plastic-looking plates: legs, joints, mandibles
  and plates all carry surface texture and wear like vanilla biters.
- Avoid visibly tiled or repeated patterns; vary scale, rotation and
  breakup so nothing reads as a pattern swatch.
- Roughness varies with the surface (wet, worn, dusty, polished), so
  highlights break up instead of sliding evenly.

## Bright colour, never grey (the user, a hard rule)

"For a lot of models, wherever you see grey colour in the textures, that's a
no-go. The textures have to be bright coloured, because it's super hard to
make out the details in a grey-coloured texture."

- No large grey, black or desaturated surface on any creature. Every hard
  surface carries a clear, saturated hue from its family palette: basalt
  reads as warm red-brown or bronze-black with coloured temper edges, not
  charcoal; rock reads as coloured stone; metal reads as painted, anodised or
  rusted colour, not gunmetal; chitin reads as jewel colour.
- Darkness lives only in cavities, joints and shadows, never as the base
  colour of a surface.
- Detail should read through colour and value changes together: lighter,
  more saturated high points and edges against deeper but still coloured
  recesses.
- Measure it: the median saturation of the creature's lit, non-glow pixels
  should be clearly above the vanilla biter's, and no more than about 15 % of
  its body pixels may be near-grey (saturation under 0.15). Report both.

Colour round (requested now, for every creature): render three bright palette
options (A, B, C) within the family's look, each at the game camera at
128 px per tile, calm and mad, beside the vanilla comparison enemy, as
`hd/review/<creature>-palette-A.png` (and B, C), plus one strip with all
three side by side, `<creature>-palettes.png`. Put your recommendation first
as A. Then stop for the user's pick, as at a review checkpoint.

## Fixed technical choices

- Resolution (corrected by the pilot; the first version of this line was
  wrong). Factorio draws zoom 1 at 32 screen px per tile, and on-screen size
  is sheet px times `scale`, so **sheet px per tile x scale = 32**, always.
  Vanilla biters use 128 px per tile at `scale = 0.25` (small biter frames
  398x310 at 0.5 x 0.5). So:
  - colour layers: 128 px per tile at `scale = 0.25`, the same density as
    vanilla biters;
  - glow and shadow layers: 64 px per tile at `scale = 0.5` is enough (they
    are soft or additive, and still 2x supersampled at zoom 1).
  Check the creature's on-screen size against the old one: it must not
  change. Pay for resolution with fewer frames or directions, never the other
  way round. 16 directions are enough for walkers and flyers; keep what
  segments need.
- Lighting (measured by the pilot from vanilla biter and spitter sheets):
  key light from the west (upper left on screen); shadows fall almost due
  east, 1.02 tiles per tile of height, so with the unstretched camera the sun
  is about 44 to 45 degrees high (Blender vector towards the light about
  (-1.02, 0, 1), normalised; an earlier 34.8 degree figure assumed the
  stretched camera and is wrong). Near-hard shadow edges (1.1 to 1.4 px at
  64 px per tile). Match this in your render rig, including the shadow sheet.
- Sheen: keep each family's angle-shifting look (each direction a different
  hue), but only on hard plates and edges. Form first, shine second.
- Surface detail: sculpted or modelled plates and segments, bevels, bump or
  displacement, chips and edge wear, cavity/ambient-occlusion darkening,
  roughness variation, a little dust, ash, frost or grime in the crevices as
  fits the planet.
- Calm and mad twins stay distinct as in round 7: mad glows a notch hotter
  and brighter, its pulse faster, plus the family cue (Vulcanus embers and
  heat haze, Gleba spores and flicker, Fulgora sparks over the plates,
  Aquilo frost mist and glints). Speeds and cooldowns are unchanged.
- Family looks (round 6), keep them:
  - Vulcanus: rainbow obsidian, heat-tint edges in temper colours (straw,
    bronze, purple, steel blue), magma glow. The wyrm's veins dim amber when
    calm, deep lava red when hunting.
  - Gleba: jewel-beetle chameleon chitin (emerald, teal, violet, copper),
    oil-slick membranes, bioluminescent glow.
  - Fulgora: holographic foil over painted scrap panels, rainbow-anodised
    metal on legs, claws and bolts; the wraith's bell is holographic glass
    with a prismatic rim.
  - Aquilo: mother-of-pearl shells, opal flashes inside crystals and ice,
    prismatic edges; cyan calm, violet and magenta when hunting.
- Video memory: the user decided "full resolution every frame" (asked about
  the Scrap Mimic and Glacier Hulk at 500 to 600 MB). Do not cut frames,
  directions or resolution to save video memory; measure it and report the
  number.

## Scope per creature

Every sprite layer of your creature: colour, glow (calm and mad), shadow, for
every animation it has (run, attack, idle or dormant poses, segments, legs,
variants), plus its corpse or husk. Its effects (projectiles, explosions,
stickers) stay as they are unless they are clearly below the new standard
next to the body; if you redo one, say so.

## Files: own yours, touch shared ones surgically

- Blender sources: `dev/blender/hd/<creature>/` (new). You may copy from the
  family folder (`dev/blender/<family>/`), never edit the family's shared
  files there.
- Sprites: `graphics/hd/<creature>/` (new).
- Sheet definitions: `prototypes/hd/<creature>.lua` (new), returning what the
  family prototype file needs for your creature.
- The family prototype file (`prototypes/cinder.lua`, `gleba.lua`,
  `gleba_fly.lua`, `fulgora.lua`, `aquilo.lua`, `wyrm.lua`, and the
  `*_sprites*.lua` files) is shared with other agents. Change only your own
  creature's lines, with small targeted Edit calls, re-reading the file right
  before each edit. Never rewrite a shared file whole.
- Old graphics stay until the end; the orchestrator removes what nobody uses.
- No commits, no pushes.

## Shared machine: slots, runs, rules

- GPU: wrap every Blender render in `dev/hd-slot.sh gpu <command>` (6 at a
  time across all agents, and one per creature: the creature comes from the
  `hd/<creature>/` path in the command, or `HD_OWNER`). The machine is
  CPU-bound (tessellation, denoise, saving), so more parallel jobs per
  creature would not finish sooner. Use Cycles on the GPU with denoising and sensible
  samples. Check `nvidia-smi` before a long batch.
- Game clients: hold `dev/hd-slot.sh client ...` for a whole rig session
  (3 at a time). High-quality captures use `dev/rig.sh` (high graphics, game
  audio, private display). Before starting a client, `free -m`: stop if
  under 8 GB would remain.
- Test runs: `HARNESS_RUN=$PWD/.run/<creature>-tests dev/run-tests.sh`, never
  the default run folder (others use it). Rig names `<creature>-hd`.
- Load the `factorio-client-testing` skill before launching Factorio and
  follow it: private Xvfb only, never the user's display, ~/.factorio, saves
  or the Steam install; clean up exactly what you started; ALT mode on in
  every capture; no `pgrep -f` wait loops (wait on PIDs).
- Heavy jobs under `taskset -c 2-31`.
- At the end, `dev/run-tests.sh` (with your HARNESS_RUN) prints ALL PASS.

## Evidence (in `/data/src/mts-promo-media/alien-wildlife-enemies/hd/<creature>/`, with captions.txt)

- In-game lineup stills, high graphics, ALT on, on your planet's ground at
  zoom 1 and zoom 2, by day and at dusk: the new creature calm and mad, the
  old one, and the closest vanilla enemy in size (biters, spitters,
  pentapods, demolisher segments, as fits), all in one frame.
- A 16-direction (or all-direction) contact sheet, old against new.
- A 10 to 20 s clip with game sound: calm, turning mad, attacking a small
  factory beside a wall.
- Measured video memory, old and new.

## Review checkpoint: the user validates the model before production

The user: "if you can get these models validated by me as soon as you get
them to some image form, that will be excellent. Even better if I can just
open them in Blender."

As soon as the model and its materials exist (before the full
direction-by-frame production renders), stop and hand it over:

1. Save a review file the user can open in their Blender (5.3.1, the same
   one you render with): `/data/src/mts-promo-media/alien-wildlife-enemies/hd/review/<creature>.blend`.
   - Pack everything into it (File > External Data > Pack Resources, or
     `bpy.ops.file.pack_all()`), so it opens on its own.
   - Have it open ready to look at: the creature posed in its calm material,
     a "Factorio camera" at the game's view angle and your matched lighting,
     plus a free orbit view. Put the mad material on a second copy beside it,
     or in a clearly named second scene.
   - Name objects and materials plainly (Head, Thorax, Plates, Legs...).
   - Leave render settings at something quick to preview (EEVEE or a few
     Cycles samples) so the viewport and F12 respond fast.
2. Render review images to the same folder:
   - `<creature>-review.png`: calm and mad at the Factorio camera, and a
     three-quarter close-up, at a readable size;
   - `<creature>-vs-vanilla.png`: one game-angle frame at true game scale
     (128 px per tile), placed beside the matching vanilla sprite frame cut
     from __base__ / __space-age__ graphics, same background.
   - Viewing (learned the hard way): Blender does not keep a file set to open
     in Rendered shading; it comes back as Solid, which shows a grey
     model with no texture at all. The user opened two reviews that way and
     saw no texture. So save the file in Material Preview (that persists),
     looking through the Factorio camera, with Cycles preview samples about
     64 and viewport denoising on, and add a Text datablock named
     `HOW TO VIEW` that says: press Z and choose Rendered (or press F12) to see
     the real displacement and texture. Check by reopening the saved file
     with the UI (not -b) that it opens in Material Preview.
3. Send the main session one message with SendMessage(to: "main"): "review
   ready", both paths, and what you want the user to look at.
4. Then end your turn and wait. Do not start the production renders. The
   main session resumes you with the user's verdict (approved, or what to
   change). A change request means another review round, same files.

## Progress (the user wants detailed progress and time estimates)

- Keep `/data/src/mts-promo-media/alien-wildlife-enemies/hd/<creature>/progress.md`
  up to date, at least every 20 minutes while working, each entry
  timestamped with: phase, done (with numbers), next, estimate of time left
  for your creature and confidence, problems.
- Send a short message to the main session with SendMessage(to: "main") when
  you finish each phase (study / model / materials / lighting / render /
  sheets and prototypes / in-game evidence / iteration N), in the same five
  lines. Not more often: twelve agents report to one place.

## Final report

Before and after images (paths), what changed in model, materials, lighting
and resolution, video memory before and after, an honest verdict against
vanilla including any remaining gap, files you touched.

## Shipped resolution and the size cap

The render pipelines output colour sheets at 128 px per tile (scale 0.25);
glow, light and shadow sheets at 64 px per tile (scale 0.5). The release zip
must stay under 80 MB (the mod portal limit is about 262 MB, and the user
wants a small mod), so after every re-render run, from the repo root:

1. `python3 dev/shrink_sheets.py` halves every colour sheet frame by frame to
   64 px per tile (scale 0.5; vanilla's own high-resolution detail), rewrites
   the width, height and scale in `prototypes/hd/*.lua`, and verifies the
   result against a data.raw dump. It is idempotent.
2. `python3 dev/compress_pngs.py` palette-compresses every PNG in `graphics/`
   (256 colours, dithering 0.8, oxipng); the sheets ship as palette PNGs.

Glow, light and shadow sheets keep their render resolution. Do not commit
the 128 px sheets.
