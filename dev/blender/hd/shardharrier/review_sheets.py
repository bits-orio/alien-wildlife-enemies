"""Review images for the user (HD-SPEC "Review checkpoint").
    python3 review_sheets.py <review_render_dir> <look_raw_dir> <review_dir>
<creature>-review.png: calm and hunting at the Factorio camera, the
three-quarter close-up, and a strip of game frames (four directions and the
attack dive) at sheet density (128 px per tile) in their game composites.
<creature>-vs-vanilla.png: one game-angle frame at true game scale beside
the old harrier, a medium spitter and a destroyer robot, same Aquilo ground,
at 128 px per tile (zoom 4) and at zoom 2."""
import os, sys
from PIL import Image, ImageDraw
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hpost, lineup
from look import ground, CALM, HUNT

rv, raw, out = sys.argv[1:4]
game = Image.open(os.path.join(rv, "review-game.png")).convert("RGB")
orbit = Image.open(os.path.join(rv, "review-orbit.png")).convert("RGB")
orbit = orbit.resize((int(orbit.size[0] * game.size[1] * 1.6 / orbit.size[1]), int(game.size[1] * 1.6)), Image.LANCZOS)
ppt = 128
frames = [("run", 2, 0, CALM), ("run", 2, 3, CALM), ("run", 6, 5, HUNT), ("attack", 2, 3, HUNT)]
tiles = []
for anim, d, f, mood in frames:
    if not os.path.exists(hpost.raw_path(raw, "color", anim, d, f)):
        continue
    W, H = int(6.4 * ppt), int(4.4 * ppt)
    bg = ground("ice-smooth.png", (W, H), ppt)
    im, _ = hpost.compose(raw, anim, d, f, ppt, tint=mood[0], glow=mood[1], bg=bg, origin=(int(2.6 * ppt), int(3.3 * ppt)))
    ImageDraw.Draw(im).text((6, 6), "%s dir %d frame %d, %s, 128 px/tile" % (anim, d, f, "calm" if mood is CALM else "hunting"), fill=(255, 90, 90, 255))
    tiles.append(im.convert("RGB"))
half = (len(tiles) + 1) // 2
rows = [tiles[:half], tiles[half:]]
strip_w = max(sum(t.size[0] for t in r) for r in rows)
Wt = max(game.size[0], orbit.size[0], strip_w)
sheet = Image.new("RGB", (Wt, game.size[1] + orbit.size[1] + 2 * tiles[0].size[1] + 60), (28, 30, 36))
dr = ImageDraw.Draw(sheet)
y = 0
dr.text((8, y + 4), "Factorio camera (45 deg orthographic, vanilla light): calm left, hunting right", fill=(255, 255, 255))
sheet.paste(game, (0, y + 20)); y += game.size[1] + 20
dr.text((8, y + 4), "Three-quarter close-up (Orbit_camera), calm", fill=(255, 255, 255))
sheet.paste(orbit, (0, y + 20)); y += orbit.size[1] + 20
dr.text((8, y + 4), "Game composites: colour x body tint + glow x glow tint + shadow, on Aquilo ice", fill=(255, 255, 255))
for r in rows:
    x = 0
    for t in r:
        sheet.paste(t, (x, y + 20)); x += t.size[0]
    y += tiles[0].size[1]
sheet.save(os.path.join(out, "shardharrier-review.png"))
print("review", sheet.size)

p4 = lineup.panel(raw, 2, 1, 4, "ice-smooth.png")
p2 = lineup.panel(raw, 2, 1, 2, "snow-flat.png")
p1 = lineup.panel(raw, 2, 1, 1, "ice-smooth.png")
Wv = max(p.size[0] for p in (p4, p2, p1))
vs = Image.new("RGB", (Wv, p4.size[1] + p2.size[1] + p1.size[1]), (28, 30, 36))
yy = 0
for p in (p4, p2, p1):
    vs.paste(p.convert("RGB"), (0, yy)); yy += p.size[1]
vs.save(os.path.join(out, "shardharrier-vs-vanilla.png"))
print("vs", vs.size)
