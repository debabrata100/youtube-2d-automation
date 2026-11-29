# M4.4–M4.6: Silent comedy pilot, natural laughs, character redesign

Status: engine work complete; the Black Hole Short is in draft review. No paid API requests were made (silent film, licensed music and SFX, local rendering).

## M4.4: Silent comedy pilot ("Don't Touch the Black Hole")
- `render: 'toon'` figure renderer (`src/engine/kit/ToonFigure.tsx`), the `gag` kit with comedy props, the black hole and text cards (`src/engine/kit/Comedy.tsx`).
- Physics-based motion helpers (`scripts/authoring/motion.py`): Paczyński–Wiita whirl orbit, Schwarzschild horizon fall, thrust burns.
- Thrusters on the suit (`thrust` track), crew gaze (`gaze` track), red-shift layer tint, `hideSceneCaptions`.
- Silent-film pipeline (`scripts/prepare-silent-story.ts`): mumble voices, licensed `clips`, music cues with `frame`/`until`.
- Mixer fixes: no hang without music; gaps between cues stay silent.

## M4.5: Natural laughs
- Eight acted laugh poses, plus `laughShake`/`laughPulse`: a "ha-ha" body rhythm driven by a `laugh` intensity track.
- A laughing face with a mouth that opens on each "ha", squeezed eyes, cheeks, and tears near full intensity.
- Fix: Pip faced away from the crew (he inherited Arka's left-facing setting).

## M4.6: Character redesign
- Suit: tapered, padded limbs with fold rings; a barrel torso with shoulder pads; a visible life-support pack; gloves with thumbs; moon boots.
- Per-character silhouettes in `scripts/authoring/cast.py` (`dress()`):
  - Rook: tall, broad, antenna.
  - Pip: short and round.
  - Nova: slim, ponytail.
  - Arka: medium, head lamp.
  - Each has a shoulder patch, and Pip has a skin tone.
- Bolder faces (larger eyes, pupils, brows and mouths), friendlier neutral lids.
- Lighting: `lightAngle` (the Short lights each crewmate from the black hole), rim only on the lit edge, contact `shadow` track, idle breathing.
- Short re-staged: crew 1.5× larger, plus three reaction close-ups (Pip's dizzy return, Rook laughing, the stare with the fact card).
- Fixed a capsule-arc rendering glitch by drawing limb segments as a quad between two circles.

## Verification
- `tsc` clean; 40 test files, 502 tests pass. The new `src/tests/toon-crew.test.tsx` covers the schema, laugh rhythm and rendering of all four crew.
- Cast sheet and Short frames checked at phone size.

## Limitations / next
- The toon renderer is a front 3/4 view only; profile and back views are not drawn.
- The black hole and backgrounds are unchanged (improvement items 5–8 remain).
- The full-resolution render on the Mac and the upload sheet are still to do.
