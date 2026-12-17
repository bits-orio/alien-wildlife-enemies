"""go-locate.py <recording.mp4>: seconds into the recording at which awe-film's
`go` cleared the console (the typed command line in the bottom-left corner
disappears): the largest one-frame drop of bright pixels there in the first 14 s.
That works on dark ground; on snow it can pick the wrong frame, so a result outside the
window where the clear always lands (4 to 6 s: the lua command takes about 2 s to type plus the
6 s lead) falls back to 4.95, the value every take measured on dark ground gave (4.9 to 5.0)."""
import subprocess, sys
import numpy as np
cmd = ["ffmpeg", "-v", "error", "-t", "14", "-i", sys.argv[1], "-vf", "fps=10,crop=300:30:0:672,format=gray", "-f", "rawvideo", "-"]
d = np.frombuffer(subprocess.check_output(cmd), dtype=np.uint8).reshape(-1, 30, 300).astype(float)
cnt = np.array([(f > 190).sum() for f in d])
drop = cnt[:-1] - cnt[1:]
t = (int(drop.argmax()) + 1) / 10
print(t if 4.0 <= t <= 6.0 else 4.95)
