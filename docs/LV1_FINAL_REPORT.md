# Long video 1 · "What If Earth Moved to the Center of the Milky Way?" · final (13 Dec 2026)

## Delivered
- Final video, 4:31, 1080p30, −14 LUFS: `Downloads/gahanarka-upload/32-galactic-centre-long/`
- Thumbnail A (chosen) + B and C, English SRT (whole sentences), upload notes (title, description with chapters, sources, credits, end screen, pinned comment)
- Two launch Shorts (26.8 s and 23.1 s, looped, captions burned in, "FULL JOURNEY ↓" pointer) + notes
- Paid usage: **one** ElevenLabs request (3,135 characters, voice q80kpsDmnu4IR4Zm7jWZ, eleven_multilingual_v2). Everything else free (NASA/ESO/Webb/EHT images and videos, Pexels, YouTube Audio Library).

## Pipeline (scripts/lv1)
| Script | Does |
|---|---|
| `full_lines.py` | The script v2.1 as 44 numbered lines (section, text, pause, mark) |
| `make_story.py` | Story + storyboard JSON for the ElevenLabs narration job |
| `radio_cut.py` | Cuts the paid take into lines (character alignment), re-inserts planned pauses, music cue map anchored to story beats (`LV1_SCORE=v3`), ducking, SFX, ambience. Writes the mix and the timing JSON (`timing-final.json`, with per-character times). `VOICE_OUT=` writes a voice-only stem |
| `coldopen.py` | Cold open (0:00–0:46) as JPG frames: kinetic type, questions, title over Earth at the centre |
| `cut.py` | Everything after the cold open: ~70 shots, HUD (counter, sky meter, checklist, step cards), 2.5D tilted galaxy maps, one colour grade, brand sting, cold-open inserts. `--from/--to` segments, `--stills` |
| `galaxy/` | Our own 3D galaxy renderer (C core + Python flights): Step 1–4 and home flights |
| `hero.py` | Earth at the centre (NASA Earth lit by the core over our renderer's nuclear cluster) |
| `kinetic.py` | Adaptive, readable on-screen type (contrast ≥ 4.5:1) |
| `captions.py` | SRT from the timing JSON, whole sentences |
| `thumbs.py` | Three thumbnails from the film's own images |
| `shorts.py` | Vertical launch Shorts from the same narration and assets (`night`, `suns`) |

Rebuild (container paths shown; on the Mac use `LV1_ASSETS=assets/footage/lv1`):
```
python3 scripts/lv1/radio_cut.py NARRATION-METADATA.json mix.wav timing.json
python3 scripts/lv1/coldopen.py scripts/lv1/timing-coldopen-final.json COLD_FRAMES/
python3 scripts/lv1/cut.py timing.json part.mp4 --from 0 --to 68
python3 scripts/lv1/shorts.py night short.mp4
```
Asset sources, licences and credits: `assets/LIBRARY.md`.

## Quality vs the reference (What If, 2.3M views)
Script 8.6 vs 5.1; picture and sound 7.8 vs 7.8 (we win on information design, realism, picture-matches-words; they win on 3D polish, pro voice, composed score). Details: Project doc `claude/long-video-1-final-v2-assessment.md`.

## Limitations and technical debt
- `cut.py` is a single 900-line file with long-video-1 shot logic; reusable parts (HUD, grade, 2.5D maps, mass counter, flare clock, kinetic type, radio mixer) should move to a shared module before long video 2.
- The cold open is a separate frame renderer (`coldopen.py`); merge into the same shot system.
- Music is library tracks, so cue placement depends on each track's own structure.
- No automated tests for these scripts; checks were stills, contact sheets every 2 s and loudness measurements.

## Recommended next milestone
Extract the reusable long-video toolkit (HUD, grade, tilted maps, mixer, captions, Shorts builder) into `scripts/longform/` with a JSON shot list, so long video 2 takes days, not a week. Wait for Debabrata's approval.
