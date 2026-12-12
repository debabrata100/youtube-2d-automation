"""After --prepare-only: extend each caption cue to the next cue's start when the gap is short (< 0.7 s), so the screen is
never caption-free during a natural pause. Patches captions/captions.json and narration-props.json (which the renderer reads).
Usage: python3 scripts/andromeda/fill_caption_gaps.py jobs/<job>"""
import json, sys, pathlib
def walk(o):
    if isinstance(o, dict):
        if isinstance(o.get('cues'), list): return o
        for v in o.values():
            r = walk(v)
            if r: return r
for rel in ('captions/captions.json', 'narration-props.json'):
    p = pathlib.Path(sys.argv[1]) / rel; d = json.loads(p.read_text()); cues = walk(d)['cues']; n = 0
    for a, b in zip(cues, cues[1:]):
        gap = b['startFrame'] - a['endFrame']
        if 1 < gap < 21: a['endFrame'] = b['startFrame'] - 1; n += 1
    p.write_text(json.dumps(d, indent=1)); print(rel, 'filled', n, 'gaps')
