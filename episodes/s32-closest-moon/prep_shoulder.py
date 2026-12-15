"""Prepare Debabrata's over-the-shoulder clip for Short 33 (VID20261214174141: he holds his little finger up to the
night sky). Writes the chosen frames at 1080x1920 and the background's motion, so the composited Moon stays fixed to
the sky while the hand moves. Usage: python3 prep_shoulder.py CLIP.mp4 OUT_DIR [first] [last] [ref]

The background is tracked by template matching on the lit building low in the frame (x 340-540, y 1220-1420 of
frame 236); match scores stay ~0.9 over frames 274-326, where the little finger rises toward the Moon."""
import sys, os, json, subprocess, numpy as np, cv2

clip, out = sys.argv[1], sys.argv[2]
first = int(sys.argv[3]) if len(sys.argv) > 3 else 274
last = int(sys.argv[4]) if len(sys.argv) > 4 else 326
os.makedirs(out, exist_ok=True)
if not os.path.exists(f'{out}/f_{last:04d}.jpg'):
    subprocess.run(['ffmpeg', '-v', 'error', '-i', clip, '-vf', 'scale=1080:1920:flags=lanczos',
                    '-q:v', '2', '-start_number', '0', f'{out}/f_%04d.jpg'], check=True)   # every frame, numbered as decoded


def gray(i):
    return cv2.GaussianBlur(cv2.cvtColor(cv2.imread(f'{out}/f_{i:04d}.jpg'), cv2.COLOR_BGR2GRAY), (5, 5), 0)


x0, y0, w, h = 340, 1220, 200, 200
ref = int(sys.argv[5]) if len(sys.argv) > 5 else 236                     # a sharp frame showing the building
tpl = gray(ref)[y0:y0 + h, x0:x0 + w]
raw = {}
for i in range(first, last + 1):
    r = cv2.matchTemplate(gray(i), tpl, cv2.TM_CCOEFF_NORMED)
    _, score, _, loc = cv2.minMaxLoc(r)
    raw[i] = (loc[0] - x0, loc[1] - y0, score)
low = [i for i in raw if raw[i][2] < .7]
if low:
    raise SystemExit(f'background match too weak at frames {low}')
bg = {}
for k in (0, 1):
    v = np.array([raw[i][k] for i in range(first, last + 1)], float)
    s = np.array([v[max(0, j - 3):j + 4].mean() for j in range(len(v))])
    for j, i in enumerate(range(first, last + 1)):
        bg.setdefault(i, [0.0, 0.0])[k] = float(s[j])
json.dump(dict(first=first, last=last, fps=30, bg=bg), open(f'{out}/track.json', 'w'), indent=0)
print('frames', first, last, 'background drift', bg[last])
