# Long-video toolkit (`scripts/longform`)

One spec file describes a long video or a Short; the toolkit turns it into the picture, the sound mix, captions, the
YouTube description and a QA report. Long video 1 is the first spec (`episodes/lv1/`), and its rebuild matches the released
film exactly (picture: 102 checked frames identical, including every crossfade; sound: sample-identical; captions identical).

## What's in it
| Module | Does |
|---|---|
| `timeline.py` | Narration timing + anchors: `L9` (line 9 starts), `E11+0.6` (0.6 s after line 11 ends), `W11:hangs-0.15` (the word "hangs" in line 11, exact from the voice alignment), `S:s1` / `SE:s1` (section start/end), `title`, `total`, numbers |
| `api.py` | Drawing helpers for every shot: stills with Ken Burns moves, clips, pre-rendered flights, readable text (`put`), labels and credits. Text gets an adaptive dark backing on bright backgrounds |
| `film.py` | Builds the shot list from the spec and draws any frame: shots, 0.3 s crossfades, pre-rendered cold open with inserts, on-screen devices, one colour grade |
| `devices.py` | Progress counter + meter, question checklist, step cards, verdict strip, kinetic questions, callouts, running clock, brand sting |
| `grade.py` | The channel look: gentle contrast, blue shadows, warm highlights, glow, vignette, grain |
| `kinetic.py` | Kinetic typography (moved from `scripts/lv1`; the old path still works) |
| `sound.py` | Cuts the paid take into lines, re-inserts pauses, lays music cues so a chosen moment of each track lands on a story moment, ducking, breaths, silences, ambience, synthesised and sampled effects, plug-in hook; writes mix + timing |
| `outputs.py` | Captions (whole sentences, always ≤ 2 lines of 42 characters), description (hook, chapters, sources, credits), master to −14 LUFS |
| `qa.py` | The lessons-learned checks (below) |
| `build.py` | The command line |

## Make a video
1. Copy `episodes/_template/` to `episodes/<id>/`, write `lines` (the script, one entry per narration line with section, pause and mark).
2. Run the paid narration only after the dry run is checked (CLAUDE.md rules), then the sound build; it writes the timing:
   `python3 scripts/longform/build.py sound episodes/<id>/spec.json jobs/<job>/audio/narration-metadata.json mix.wav episodes/<id>/timing.json`
3. Write `shots` (one per beat; `still`, `clip`, `flight` or a `plugin` function in `episodes/<id>/plugins.py` for pictures only this story needs), `devices`, `notes` and `audit`.
4. Check stills, then render: `build.py stills SPEC out/ --at 10,62.5,140` and `build.py picture SPEC picture.mp4`.
5. `python3 -c "import sys; sys.path.insert(0,'scripts'); from longform import outputs; outputs.master('picture.mp4','mix.wav','final.mp4')"`
6. `build.py captions SPEC final.srt`, `build.py notes SPEC notes.md`, `build.py qa SPEC --video final.mp4`. Fix every FAIL before upload.

Machine-specific folders go in the environment, not the spec: `LONGFORM_ASSETS` (extra media folders, searched first),
`LONGFORM_FLIGHTS`, `LONGFORM_COLD`, `LONGFORM_TIMING`.

## Shorts (`"layout": "short"`)
A Short is a spec too (examples: `episodes/lv1/shorts/night.json`, `suns.json`, the long video's two launch Shorts; both
rebuild identical to the released files). Differences from a long video:
- `source`: `{spec, segments [[line, from_word or null, pause after], ...]}` cuts the narration from a long video's take
  (no new paid narration). Anchors then count the Short's own lines from 0 (`L1` = the Short's second piece).
- 1080 x 1920 canvas; shots cut without crossfades; the shot's label and credit sit top left.
- `devices.captions` burns in 1-3-word captions (keywords coloured), the first one on screen at frame 0;
  `devices.pointer` adds a quiet "FULL JOURNEY ↓" to the Related-video link in the last seconds; `devices.overlays`
  runs plug-in drawing after the grade (e.g. a live counter); `devices.clock` takes a position and size.
- Plug-in shots may read the Short's clock directly (`api.NOW`, `at('W2:twenty-seven')`) when a move is timed to words.
- Sound: `build.py short-sound SPEC VOICE_STEM.wav MIX.wav` (the stem is `VOICE_OUT` of the long video's sound build),
  then `build.py short SPEC OUT.mp4 MIX.wav` (picture + mix, -14 LUFS).
- QA adds the Shorts rules: length (≤ 60 s; 20-35 s for one idea), a caption at 0 s, movement in the first 0.5 s,
  no other text over the captions, and whether the last frame loops back to the first.

## Shot fields
`from` (default: the previous shot's `to`), `to`, `label` (what it is: REAL PHOTO, ILLUSTRATION, ANIMATION…), `credit` (on screen),
`uses` (sources that need crediting in the description but not on screen), `xf` (crossfade, 0.3 s), `hud` (show the counter),
`darken`, `dim_out` ([amount, from s before end, to s before end]).
- `still`: `file`, `max`, `zoom` [z0, z1], `centre` [[x, y], [x, y]] (image fractions), `fit` cover|contain
- `clip`: `file`, `start`, `speed`, `zoom`, `zoom1`, `cx`, `cy`
- `flight`: `name`, `speed`, `start` {`const`, `since` (anchor), `flight_end` (× the flight's length), `shot_dur` (× this shot's length)}
- `plugin`: `fn`, `args` (values may be `{"rel": anchor}` = seconds into the shot, `{"at": anchor}` = film time), `wrap` (a plug-in wrapper such as a 2.5D tilt), `shift`, `dur`

## QA (`build.py qa`)
| Check | Rule (from `claude/lessons-learned.md`) |
|---|---|
| spec | shots run forward with no gaps; every media file exists on this machine |
| numbers | every narration line with a number has an `audit` entry naming the shot/device that shows it, on screen while it's said (`{"none": "why"}` = spoken only, a warning) |
| credits | third-party media has an on-screen credit; every owner in `credit`/`uses` is named in the description (CC BY / BY-SA); animations without a label are flagged |
| contrast | every settled text ≥ 4.5:1 (≥ 3:1 for letters ≥ 40 px) against what's around it, sampled every 2 s outside transitions |
| captions | ≤ 2 lines × 42 characters; chapters start at 0:00, ≥ 3, each ≥ 10 s |
| motion | (with `--video`) no still stretch over 3 s |
| loudness | (with `--video`/`--audio`) −14 ± 1 LUFS, true peak ≤ −1 dBTP |

`python3 -m unittest scripts/longform/test_longform.py` runs the unit tests (no media needed).

## Long video 1 on another machine
Media: `assets/footage/lv1` and `assets/lv1` (see `assets/LIBRARY.md`). Our own renders are not in git: the galaxy flights
(`scripts/lv1/galaxy`, 6 videos) and the cold-open frames (`python3 scripts/lv1/coldopen.py scripts/lv1/timing-coldopen-final.json DIR/`);
point `LONGFORM_FLIGHTS` / `LONGFORM_COLD` at them.

## Not yet in the toolkit
- The cold open is still its own frame renderer (`scripts/lv1/coldopen.py`); the film lays shots over its frames.
- Thumbnails are still a per-video script (`scripts/lv1/thumbs.py`, which uses `cut.py`); `scripts/lv1/shorts.py` and
  `cut.py` stay as the reference the rebuild tests compare against.

## Shorts with their own narration (added 13 Dec 2026, Short 33 "The Closest Full Moon Since 2018")
A Short no longer has to be cut from a long video's take. Give the spec `lines` (no `source`) and:
1. `build.py scratch-timing SPEC OUT.json`: estimated timing (12.5 characters/s) so stills and QA run before any paid narration.
2. One paid take (`npm run narration:synthesize`, after approval), then `build.py take-timing SPEC TAKE_DIR timing.json [--tail 0.9]`: exact line and word times from the take's character alignment.
3. `build.py short-sound SPEC TAKE_DIR/audio/narration.wav MIX.wav`: the whole take placed at `lead`, any sample rate (24 kHz takes are resampled).
4. `build.py short SPEC OUT.mp4 MIX.wav`, then `qa`.
Spec option `hud_from` (seconds) keeps the what-it-is tags and credits off the first frames (frame 0 stays clean).
Real footage in a Short: see `episodes/s32-closest-moon/prep_hand.py` (track a feature per frame, lock the clip to it, key a dark background).
