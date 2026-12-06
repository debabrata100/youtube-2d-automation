"""Free scratch narration for review (no paid requests): synthesise a story's beats with local Piper TTS and write a job
folder that render-cached-story.ts accepts (audio/narration.wav + audio/narration-metadata.json with character timings).

Character timings are estimated: each sentence's speech span (silence trimmed) is shared out by character count. Good
enough for caption timing and word anchors while Debabrata reviews the cut; the approved paid narration replaces it.

Usage: python3 scripts/scratch-narration.py stories/<id>.json jobs/<id>-scratch-1 [--voice en-us-ryan-high] [--speed 1.0]
"""
import hashlib, json, pathlib, re, subprocess, sys, tempfile, wave
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
VOICES = pathlib.Path('/home/claude/tts/voices')
RATE = 24000
args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith('--') and not sys.argv[i - 1].startswith('--')]
opt = {sys.argv[i][2:]: sys.argv[i + 1] for i in range(1, len(sys.argv) - 1) if sys.argv[i].startswith('--')}
if len(args) != 2: sys.exit(__doc__)
story = json.loads(pathlib.Path(args[0]).read_text())
job = pathlib.Path(args[1]); (job / 'audio').mkdir(parents=True, exist_ok=False)
voice = opt.get('voice', 'en-us-ryan-high'); speed = float(opt.get('speed', '1.0'))
GAP_IN, GAP_BEAT = .22, .38


def synth(text):
    with tempfile.TemporaryDirectory() as d:
        out = pathlib.Path(d) / 's.wav'
        subprocess.run(['python3', '-m', 'piper', '-m', str(VOICES / f'{voice}.onnx'), '--length-scale', str(1 / speed), '-f', str(out)],
                       input=text.encode(), check=True, capture_output=True)
        with wave.open(str(out)) as w:
            fr, raw = w.getframerate(), w.readframes(w.getnframes())
    s = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768
    if fr != RATE: s = np.interp(np.arange(0, len(s), fr / RATE), np.arange(len(s)), s).astype(np.float32)
    env = np.convolve(np.abs(s), np.ones(240) / 240, mode='same'); on = np.where(env > .01)[0]
    return s[max(0, on[0] - 120): on[-1] + 240] if len(on) else s


audio, chars, starts, ends, t, text_parts = [], [], [], [], 0.0, []
late = []
for bi, beat in enumerate(story['beats']):
    # Beats with a fixed start (narration timed to pre-rendered footage): pad silence up to it.
    if 'startSeconds' in beat:
        if t > beat['startSeconds'] + .05: late.append(f"{beat['id']} starts {t - beat['startSeconds']:.2f} s late")
        elif t < beat['startSeconds']:
            audio[-1] = np.concatenate([audio[-1], np.zeros(int(round((beat['startSeconds'] - t) * RATE)), np.float32)]) if audio else np.zeros(0, np.float32)
            if not audio: audio.append(np.zeros(int(round(beat['startSeconds'] * RATE)), np.float32))
            t = beat['startSeconds']
    sents = re.findall(r'[^.!?]+[.!?]+|[^.!?]+$', beat['narration'])
    for si, sent in enumerate(sents):
        sent = sent.strip()
        clip = synth(sent); dur = len(clip) / RATE
        if text_parts: chars.append(' '); starts.append(round(t, 3)); ends.append(round(t, 3))   # the joining space
        n = len(sent)
        for k, c in enumerate(sent):
            chars.append(c); starts.append(round(t + dur * k / n, 3)); ends.append(round(t + dur * (k + 1) / n, 3))
        text_parts.append(sent)
        gap = GAP_BEAT if si == len(sents) - 1 else (.5 if sent.endswith('...') else GAP_IN)
        audio += [clip, np.zeros(int(gap * RATE), np.float32)]
        t += dur + gap

wav = np.concatenate(audio[:-1] if 'startSeconds' not in story['beats'][-1] else audio)
if story.get('padToSeconds'): wav = np.concatenate([wav, np.zeros(max(0, int(story['padToSeconds'] * RATE) - len(wav)), np.float32)])
wav = wav / max(1e-6, np.abs(wav).max()) * .7
pcm = (wav * 32767).astype('<i2')
path = job / 'audio/narration.wav'
with wave.open(str(path), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(pcm.tobytes())
text = ' '.join(text_parts)
assert text == ' '.join(b['narration'] for b in story['beats']), 'scratch text must equal the joined beat narration'
meta = {'key': 'scratch', 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'provider': 'piper-scratch', 'model': voice, 'voice': voice, 'syntheticTestAudio': True, 'scratchForReview': True,
        'measured': {'durationSeconds': round(len(pcm) / RATE, 6), 'sampleRate': RATE, 'channels': 1, 'codec': 'pcm_s16le'},
        'audioPath': str(path.resolve()), 'sourceAudio': str(path.resolve()), 'text': text, 'characters': len(text), 'paidRequestsThisExecution': 0,
        'alignment': {'characters': chars, 'character_start_times_seconds': starts, 'character_end_times_seconds': ends}}
(job / 'audio/narration-metadata.json').write_text(json.dumps(meta, indent=1) + '\n')
for w_ in late: print('WARNING:', w_)
print(json.dumps({'job': str(job), 'seconds': meta['measured']['durationSeconds'], 'characters': len(text), 'paidRequests': 0}))
