#!/usr/bin/env python3
"""Place an approved narration take on fixed beat start times (no network, no cost).

For Shorts whose picture is pre-rendered footage: each beat has `startSeconds` in the story. The take is cut in the
silence between beats (midway between one beat's last character and the next beat's first), and silence is inserted
so each beat's first spoken character lands exactly on its start time. Samples are copied byte for byte; provider
character timings move with their segment; the hash is recomputed. Fails if a beat would start late (it overruns).

    python3 scripts/fit-narration-to-beats.py stories/<id>.json jobs/<take> jobs/<new>
"""
import hashlib, json, pathlib, struct, sys

story_path, src, dst = map(pathlib.Path, sys.argv[1:4])
story = json.loads(story_path.read_text())
meta = json.loads((src / 'audio/narration-metadata.json').read_text())
raw = (src / 'audio/narration.wav').read_bytes()

# 16-bit mono PCM data chunk
p, rate, data = 12, 0, None
while p + 8 <= len(raw):
    cid, size = raw[p:p + 4], struct.unpack('<I', raw[p + 4:p + 8])[0]
    if cid == b'fmt ':
        ch, rate, bits = struct.unpack('<H', raw[p + 10:p + 12])[0], struct.unpack('<I', raw[p + 12:p + 16])[0], struct.unpack('<H', raw[p + 22:p + 24])[0]
        assert ch == 1 and bits == 16, 'expected 16-bit mono PCM'
    if cid == b'data': data = raw[p + 8:p + 8 + size]; break
    p += 8 + size + (size & 1)
assert data is not None and rate
al = meta['alignment']; chars, s, e = al['characters'], al['character_start_times_seconds'], al['character_end_times_seconds']
text = ''.join(chars)

# character span of each beat
spans, pos = [], 0
for b in story['beats']:
    k = text.index(b['narration'], pos); j = k + len(b['narration']) - 1; pos = j + 1
    spans.append((k, j))
n_samples = len(data) // 2
cuts = [0.0] + [(e[spans[i][1]] + s[spans[i + 1][0]]) / 2 for i in range(len(spans) - 1)] + [n_samples / rate]

out, new_s, new_e, t = bytearray(), [None] * len(chars), [None] * len(chars), 0.0
for i, b in enumerate(story['beats']):
    a, z = cuts[i], cuts[i + 1]
    first = s[spans[i][0]]
    gap = b['startSeconds'] - (t + (first - a))
    if gap < -0.02: raise SystemExit(f"{b['id']} would start {-gap:.2f} s late: the take is too long for its slot")
    gap = max(0.0, gap)
    out += b'\x00\x00' * int(round(gap * rate)); t += round(gap * rate) / rate
    seg_start = t
    sa, sz = int(round(a * rate)), int(round(z * rate))
    out += data[sa * 2:sz * 2]; t += (sz - sa) / rate
    lo = spans[i - 1][1] + 1 if i else 0
    hi = spans[i + 1][0] if i + 1 < len(spans) else len(chars)
    for c in range(lo, hi):
        new_s[c] = round(s[c] - a + seg_start, 4); new_e[c] = round(e[c] - a + seg_start, 4)
pad_to = story.get('padToSeconds')
if pad_to and t < pad_to: out += b'\x00\x00' * int(round((pad_to - t) * rate)); t = pad_to

hdr = b'RIFF' + struct.pack('<I', 36 + len(out)) + b'WAVE' + b'fmt ' + struct.pack('<IHHIIHH', 16, 1, 1, rate, rate * 2, 2, 16) + b'data' + struct.pack('<I', len(out))
wav = hdr + bytes(out)
(dst / 'audio').mkdir(parents=True, exist_ok=True)
wav_path = (dst / 'audio/narration.wav').resolve()
wav_path.write_bytes(wav)
digest = hashlib.sha256(wav).hexdigest()
meta.update({'alignment': {**al, 'character_start_times_seconds': new_s, 'character_end_times_seconds': new_e},
             'sha256': digest, 'audioPath': str(wav_path), 'sourceAudio': str(wav_path), 'fittedFrom': str(src.resolve()),
             'measured': {**meta['measured'], 'durationSeconds': round(len(out) / 2 / rate, 6)}, 'paidRequestsThisExecution': 0})
(dst / 'audio/narration-metadata.json').write_text(json.dumps(meta, indent=2) + '\n')
starts = [new_s[k] for k, _ in spans]
print(json.dumps({'output': str(dst), 'durationSeconds': round(len(out) / 2 / rate, 3), 'beatStarts': starts, 'paidRequests': 0}))
