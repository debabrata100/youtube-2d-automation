"""Re-time Short 43 to the paid narration: python3 retime.py JOB_DIR
Reads JOB_DIR/audio/narration.wav + narration-metadata.json (ElevenLabs character alignment),
writes timing.json (lines and words, offset by LEAD) and voice.wav (the take placed at LEAD, 48 kHz)."""
import json, sys, os, subprocess, numpy as np
import importlib

LEAD, TAIL = 0.10, 1.9
PAUSE_BEFORE = {2: 0.8}   # extra silence before line i (film seconds), spliced into the voice on real silence
job = sys.argv[1]
meta = json.load(open(os.path.join(job, 'audio', 'narration-metadata.json')))
al = meta['alignment']; ch = al['characters']; cs = al['character_start_times_seconds']; ce = al['character_end_times_seconds']
text = ''.join(ch)
here = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(here, 'scene.py')).read()
ns = {}; exec(src[src.index('LINES = ['):src.index(']\n', src.index('LINES = [')) + 2], ns)
LINES = ns['LINES']
assert text.strip() == ' '.join(LINES).strip(), 'narration text differs from scene.LINES'

# real silence in the take (to end words where the voice really stops)
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(job, 'audio', 'narration.wav'), '-f', 'f32le', '-ac', '1', '-ar', '48000', '-'],
                     capture_output=True, check=True).stdout
a = np.frombuffer(raw, np.float32); sr = 48000
win = int(.01 * sr); e = np.sqrt(np.convolve(a ** 2, np.ones(win) / win, 'same')); loud = e > 10 ** (-45 / 20)
dur = len(a) / sr


def voiced_end(t0, t1):
    i0, i1 = int(t0 * sr), min(len(a), int(t1 * sr))
    idx = np.nonzero(loud[i0:i1])[0]
    return (i0 + idx[-1]) / sr if len(idx) else t0


lines, pos = [], 0
for li, ln in enumerate(LINES):
    ws = []
    for w in ln.split():
        k = text.index(w, pos); s = cs[k]; endk = k + len(w) - 1; pos = k + len(w)
        ws.append({'w': w, 's': s, 'e': ce[endk]})
    for j in range(len(ws)):
        nxt = ws[j + 1]['s'] if j + 1 < len(ws) else (cs[text.index(LINES[li + 1][0], pos)] if li + 1 < len(LINES) else dur)
        ws[j]['e'] = max(ws[j]['s'] + .05, min(ws[j]['e'], voiced_end(ws[j]['s'], nxt) + .03))
    for w in ws: w['s'] = round(w['s'] + LEAD, 3); w['e'] = round(w['e'] + LEAD, 3)
    lines.append({'s': ws[0]['s'], 'e': ws[-1]['e'], 'words': ws})
# extra pauses: shift later lines and remember where to splice silence into the take
splices = []
shift = 0.0
for i, l in enumerate(lines):
    if i in PAUSE_BEFORE:
        cut = (lines[i - 1]['e'] + l['s']) / 2 - LEAD - shift   # take time, in the silence between the lines
        splices.append((cut, PAUSE_BEFORE[i])); shift += PAUSE_BEFORE[i]
    if shift:
        for w in l['words']: w['s'] = round(w['s'] + shift, 3); w['e'] = round(w['e'] + shift, 3)
        l['s'], l['e'] = l['words'][0]['s'], l['words'][-1]['e']
total = round(lines[-1]['e'] + TAIL, 3)
json.dump({'lines': lines, 'total': total, 'estimate': False, 'job': os.path.basename(job.rstrip('/')),
           'requestId': meta.get('requestId')}, open(os.path.join(here, 'timing.json'), 'w'), indent=1)
src_wav = os.path.join(job, 'audio', 'narration.wav')
if splices:
    import wave
    b = (a * 32767).clip(-32768, 32767).astype(np.int16); parts, prev = [], 0
    for cut, sec in splices:
        k = int(cut * sr); parts += [b[prev:k], np.zeros(int(sec * sr), np.int16)]; prev = k
    parts.append(b[prev:])
    src_wav = '/tmp/voice-spliced.wav'
    with wave.open(src_wav, 'wb') as wv:
        wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(sr); wv.writeframes(np.concatenate(parts).tobytes())
    print('spliced', splices)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src_wav, '-af', f'highpass=f=80,equalizer=f=250:t=q:w=1:g=-3,equalizer=f=3000:t=q:w=1:g=5,highshelf=f=8000:g=2,acompressor=ratio=3:threshold=-20dB:attack=5:release=80,adelay={int(LEAD * 1000)}|{int(LEAD * 1000)},aresample=48000',
                '-ac', '2', os.path.join(here, 'voice.wav')], check=True)
print(f'timing.json: {len(lines)} lines, voice {dur:.2f} s, film {total:.2f} s')
for i, l in enumerate(lines): print(i, l['s'], l['e'], LINES[i][:40])
