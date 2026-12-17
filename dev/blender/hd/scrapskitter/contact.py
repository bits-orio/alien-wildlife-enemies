"""16-direction contact sheet, old against new (HD-SPEC "Evidence").

    python3 contact.py <raw_dir> <out.png> [px_per_tile]

Run frame 0 of every direction with shadow and calm glow, at the on-screen
size the game draws them (default 64 px per tile = zoom 2): the old skitter
(round 7 sheets, SIZE 1.35, stretched) and the HD one (size 1.7)."""
import os, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
sys.path.insert(0, HERE)
import sk_cpost as cpost
from review_sheets import old_frame, labelled, row, stack, fit, FLOOR


def main():
    raw, out = sys.argv[1], sys.argv[2]
    ppt = int(sys.argv[3]) if len(sys.argv) > 3 else 64
    rows = []
    for half in (range(0, 8), range(8, 16)):
        new = [cpost.composite(raw, "run", d, 0, ppt, glow_key="glowcalm", bg=FLOOR).convert("RGBA") for d in half]
        old = [old_frame(d, 0, "glowcalm", ppt) for d in half]
        w = max(c.size[0] for c in new + old)
        h = max(c.size[1] for c in new + old)
        rows.append(labelled(row([labelled(fit(c, w, h), "old %d" % d, 14) for c, d in zip(old, half)]), "OLD (round 7, as the game drew it)", 18))
        rows.append(labelled(row([labelled(fit(c, w, h), "new %d" % d, 14) for c, d in zip(new, half)]), "NEW (HD, palette A, size 1.7)", 18))
    sheet = stack(rows, 10)
    sheet.convert("RGB").save(out, optimize=True)
    print(out, sheet.size)


if __name__ == "__main__":
    main()
