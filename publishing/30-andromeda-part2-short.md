# 30 · Short: "A Trillion Stars Are Falling Toward Us (Part 2)" (Andromeda, the sideways drift)

Status: **final** 12 Dec 2026, not yet uploaded. Target slot: Tue 15 Dec 2026, 19:30 IST (Debabrata confirms before scheduling).
Part 2 of Short 27 ("This Is How Small We Are (Part 1)", jD6KTVqcBp8, public 12 Dec 19:30 IST).
Plan, script history and fact check: Project doc `claude/next-short-part2-beyond-milky-way.md`; lessons in `claude/lessons-learned.md`.

- Script v8 (337 characters), reviewed for retention, comprehension, belonging and honesty; built and reviewed with a free scratch voice first.
- Voice: ElevenLabs, 1 request, 337 characters, request f9fZ5PmjvSLpWPhYqJtg (job `jobs/andromeda-eleven-v8`), 25.73 s.
  (An earlier take for the withdrawn v4 script, `jobs/andromeda-eleven-1`, 375 characters, is kept but unused.)
- Final render `jobs/andromeda-v8-final-6`: 26.1 s, 1080x1920, -14.6 LUFS, -2.1 dBTP. Verifier flags only providerCaptionMapping (caption gaps closed on purpose) and quietIntentionalEnding (no fade-out: the Short loops).

Pipeline:
1. Picture: `scripts/andromeda/render_v8.py scripts/andromeda/timing-v8-take.json <out>` (night sky with the real Gaia EDR3 Milky Way band + the 2025 Hubble M31 mosaic; simplified orbit model `orbit_model.py`; timed to the take's word times).
2. Frames to `assets/footage/andromeda-part2` (git-ignored); `scripts/authoring/plan-andromeda.py` writes story + storyboard.
3. `render-cached-story.ts --prepare-only` with `config/caption-styles/shorts-low-wide.json` -> `scripts/andromeda/fill_caption_gaps.py <job>` -> `render-job-frames.ts` (2 ranges) -> `assemble-job.ts`.
4. Music: "Singularity" from 2:16 (alive at 0 s, peaks at the 90% twist), 0.5 s near-silence before "Ninety", end fade 0.2 s (new `musicEndFadeSeconds` storyboard option) so the loop doesn't restart audibly.

## Title
A Trillion Stars Are Falling Toward Us (Part 2) 🌌

## Description
Part 2 of "This Is How Small We Are": beyond the Milky Way.

Our neighbour galaxy, Andromeda (about a trillion stars), is falling toward us at about 110 km/s. Whether the two galaxies crash depends on its tiny sideways drift. In 2025, a study using Hubble and Gaia data found about a 50-50 chance of a merger in the next 10 billion years. In 2026, a new study using a slower sideways drift found 90% in its main model, but its authors say the data can't settle it yet. If they merge, it starts in about 5 billion years. Gaia's new data release (December 2026) may help decide.

Sources: Sawala et al. 2025, Nature Astronomy · Wu et al. 2026, The Astrophysical Journal Letters

Credits
Andromeda: NASA, ESA, Benjamin F. Williams (UWashington), Zhuo Chen (UWashington), L. Clifton Johnson (Northwestern); Image Processing: Joseph DePasquale (STScI)
Milky Way band: ESA/Gaia/DPAC, CC BY-SA 3.0 IGO. Acknowledgement: A. Moitinho (adapted frames shared under the same licence)
Night-sky scenes: illustration · Orbits: our own simplified model (illustration)
Music: "Singularity" (YouTube Audio Library)

How this video was made: research and script by Debabrata with AI assistance, every fact sourced; visuals made with our own code from real NASA/ESA images (not camera footage); narration voiced with AI (ElevenLabs).

#andromeda #milkyway #space #shorts

## Pinned comment
Crash or miss, what did you guess? 🌌
You can see Andromeda yourself this month: from a dark place, it's a faint smudge high in the evening sky. Part 3: how to find it. Send this to the friend you'd go stargazing with.

## Tags
andromeda, andromeda galaxy, milky way, andromeda collision, galaxy collision, space facts, gaia, hubble, part 2, shorts

## Settings
- Not made for kids · Science & Technology · Altered or synthetic content: No (illustration from real images and a computed model, generic AI narrator, disclosed in the description)
- Upload `captions-english.srt` (whole sentences per cue, for the auto-dubs)
- Playlist "Real Space, Explained" · Related video: Short 27 (jD6KTVqcBp8)
- After it is public: switch Short 27's related video to this Short; pin the comment (ask first)

## Before publishing (checklist)
- [ ] Debabrata confirms the slot (Tue 15 Dec 19:30 IST). "Last year / this year" must stay true: publish in December 2026.
- [ ] Music track listed in docs/MUSIC_SOURCES.md.
- [ ] Commitment: Part 3 "how to find Andromeda in your sky" (promised in the pinned comment).
- [ ] At 48 h and 7 days: stayed to watch %, average % viewed, last-second drop, subscribers per 1,000 views -> publishing/REGISTER.md.
