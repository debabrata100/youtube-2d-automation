"""Prepare Debabrata's hand clip for Short 32: extract the steady stretch, track the little fingernail in every frame,
and write frames + a matte-ready track. Usage: python3 prep_hand.py CLIP.mp4 OUT_DIR [start_s] [dur_s] [first] [last]
The plug-in (S32_HAND=OUT_DIR) locks each frame to the nail, keys the black background and grades the hand moonlit."""
import sys, os, json, subprocess, numpy as np, cv2

clip, out = sys.argv[1], sys.argv[2]
start, dur = float(sys.argv[3]) if len(sys.argv) > 3 else 8.0, float(sys.argv[4]) if len(sys.argv) > 4 else 6.0
first, last = int(sys.argv[5]) if len(sys.argv) > 5 else 84, int(sys.argv[6]) if len(sys.argv) > 6 else 179
os.makedirs(out, exist_ok=True)
if not os.path.exists(f'{out}/f_{last:04d}.jpg'):
    subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(start), '-i', clip, '-t', str(dur), '-vf', 'scale=1080:1920:flags=lanczos',
                    '-q:v', '2', '-start_number', '0', f'{out}/f_%04d.jpg'], check=True)
track = {}
for i in range(first, last + 1):
    g = cv2.GaussianBlur(cv2.imread(f'{out}/f_{i:04d}.jpg', 0), (5, 5), 0); m = g > 40
    sub = m[:, 540:]; ys = np.where(sub.any(1))[0]; y0 = int(ys[0])                     # fingertip (top of the hand)
    rows = [np.where(sub[y])[0] + 540 for y in range(y0 + 50, y0 + 130, 10)]
    cx = float(np.median([(r.min() + r.max()) / 2 for r in rows if len(r)])); w = float(np.median([r.max() - r.min() for r in rows if len(r)]))
    track[i] = dict(tip=y0, x=cx, w=w)
for k in ('tip', 'x', 'w'):                                                               # 5-frame median removes tracking noise
    v = np.array([track[i][k] for i in range(first, last + 1)]); s = np.array([np.median(v[max(0, j - 2):j + 3]) for j in range(len(v))])
    for j, i in enumerate(range(first, last + 1)): track[i][k] = float(s[j])
json.dump(dict(first=first, last=last, fps=30, track=track), open(f'{out}/track.json', 'w'), indent=0)
print('frames', first, last, 'finger width', np.median([t['w'] for t in track.values()]))
