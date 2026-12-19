"""A dubbed audio track for a published long video: another language's narration placed on the video's fixed
timeline, with the video's own music, effects, silences and breaths (sound.build in dub mode).

  python3 scripts/longform/dub.py SPEC TIMING.json META.json STORY.json OUT.wav OUT_PLAN.json [--lock 34,9] [--early 0.3] [--max-stretch 1.07]

SPEC       the long video's spec (music cues, effects, voice treatment)
TIMING     the published timeline (line starts/ends the picture was cut to), e.g. scripts/lv1/timing-v2.json
META       the new take's narration-metadata.json (audio next to it)
STORY      the story JSON whose beats hold the new language's lines, one per spec line (same order)

Each line starts at its published start. If it runs into the next line, it may start up to --early seconds sooner
(using the pause before it), then be sped up by at most --max-stretch (pitch kept, ffmpeg atempo), and only then spill
into the next line's spare time (that line starts later; the delay is caught up where there is room). Locked lines
never start early or late by more than 0.3 s (e.g. "No." after a held silence). Writes the mix and a plan with every
line's shift and stretch, so the fit can be reviewed before upload."""
import os, sys, json, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from longform import sound
from longform.sound import cut_take, VR, SR


def opt(name, default=None, cast=str):
    return cast(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default


def stretch(clip, k):
    """Speed a clip up by k (pitch kept) with ffmpeg's atempo."""
    if k <= 1.0005: return clip
    p = subprocess.run(['ffmpeg', '-loglevel', 'error', '-f', 'f32le', '-ar', str(VR), '-ac', '1', '-i', '-',
                        '-af', f'atempo={k:.5f}', '-f', 'f32le', '-ar', str(VR), '-ac', '1', '-'],
                       input=clip.astype(np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def schedule(clips, T, total, lock=(), early=0.3, max_k=1.07, gap=0.05):
    plan, prev_end = [], 0.0
    for i, c in enumerate(clips):
        s_nom = T[i]['start']; nxt = T[i + 1]['start'] if i + 1 < len(T) else total - 0.4
        d = len(c) / VR; slot_end = nxt - gap
        start = max(prev_end + gap, s_nom)
        if start + d > slot_end and i not in lock:
            start = max(prev_end + gap, s_nom - early)
        room = slot_end - start
        k = min(max_k, d / room) if room > 0 and d > room else (max_k if room <= 0 else 1.0)
        k = max(1.0, k)
        dd = d / k; end = start + dd
        plan.append(dict(i=i, nominal=round(s_nom, 3), start=round(start, 3), shift=round(start - s_nom, 3), stretch=round(k, 4),
                         dur=round(dd, 3), end=round(end, 3), next=round(nxt, 3), over=round(max(0.0, end - slot_end), 3)))
        prev_end = end
    return plan


def main():
    spec, timing, meta, story, out_wav, out_plan = sys.argv[1:7]
    S = json.load(open(spec)); TM = json.load(open(timing)); T = TM['lines']; total = TM['total']
    lines = S['lines']
    if story != '-':
        beats = json.load(open(story))['beats']; assert len(beats) == len(lines), 'one story beat per spec line'
        lines = [dict(l, text=b['narration']) for l, b in zip(lines, beats)]
    lock = {int(x) for x in opt('--lock', '').split(',') if x != ''}
    clips, _ = cut_take(meta, lines)
    plan = schedule(clips, T, total, lock, opt('--early', 0.3, float), opt('--max-stretch', 1.07, float))
    sr = S['sound'].get('sr', SR); N = int(total * sr); voice = np.zeros(N, np.float32)
    for p, c in zip(plan, clips):
        y = stretch(c, p['stretch'])
        up = np.interp(np.arange(0, len(y), VR / sr), np.arange(len(y)), y).astype(np.float32)
        i = int(p['start'] * sr); voice[i:i + len(up)] += up[:N - i]
    sound.build(spec, None, out_wav, out_wav.replace('.wav', '.timing.json'), dub=dict(T=T, total=total, voice=voice))
    bad = [p for p in plan if p['over'] > 0 or abs(p['shift']) > 0.6 or (p['i'] in lock and abs(p['shift']) > 0.3)]
    json.dump(dict(spec=spec, timing=timing, meta=meta, story=story, lines=plan, flagged=[p['i'] for p in bad]), open(out_plan, 'w'), indent=1)
    late = [p for p in plan if p['shift'] > 0.05]; early_ = [p for p in plan if p['shift'] < -0.05]; st = [p for p in plan if p['stretch'] > 1.0005]
    print(f"{len(plan)} lines: {len(st)} sped up (max {max([p['stretch'] for p in plan]):.3f}), {len(early_)} start early "
          f"(max {min([p['shift'] for p in plan]):.2f} s), {len(late)} start late (max {max([p['shift'] for p in plan]):.2f} s); flagged {[p['i'] for p in bad]}")


if __name__ == '__main__':
    main()
