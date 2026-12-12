# Real-sky kit (scripts/realsky/)

Real sky for any city, date and local time, from real data, with exact overlays. Built from Short 31 (Part 3); its
renderer `scripts/andromeda/render_part3.py` is the worked example of a full Short made with these pieces.

| Module | What it does |
|---|---|
| `sky.py` | Star field from the Yale Bright Star Catalogue (positions, magnitudes, colours) + ESA Gaia EDR3 Milky Way glow; stereographic camera (zenith up); `PLACES`, `when()` (local clock → UT, sidereal time); `bodies()` / `draw_bodies()` for the Moon (true size, real phase and bright-limb angle) and planets; `screen_angle()` for true orientation of photos (galaxy position angle) |
| `ephem.py` | Sun, Moon (Meeus), planets (JPL approximate elements, 1800–2050): RA/Dec, distance, Moon size and illumination |
| `zoom.py` | `ZoomSky`: one continuous camera from the wide sky into a close-up (galaxy, Moon, planet) through 5 cached resolution levels; foreground moves with the camera |
| `overlays.py` | Question bar, step chips, labels, rings, glows, self-drawing constellation lines, dashed arrow + final hop, V bisector, guess pills, counters, BGRA sprite paste |
| `roof.py` | Kolkata rooftop silhouette (parapet, water tank, TV antenna, clothes line, coconut palm) |
| `timing.py` | Word starts from a narration take → timing JSON (frame-exact total) + whole-sentence SRT |
| `preview.py` | Scouting: labelled real sky + altitude/azimuth table for a place/time in ~2 s |
| `selftest.py` | Ephemeris and geometry checks against published values (run after any change) |

## Workflow for a sky Short (target: script → scratch video in ~3 h)
1. Scout: `python3 scripts/realsky/preview.py --place kolkata --date YYYY-MM-DD --time HH:MM [--az A --alt B --vfov V] --roof`
2. Script with the skills; check every "find it" line against the scouted positions (lessons log).
3. Copy `render_part3.py` as the scene file: keep `camera(t, T)` keyframes and `frame(f, T)` overlays, swap the target layers.
4. Scratch voice → `timing.py` marks → render → plan → Remotion → review; then one paid take → `timing.py` again → final.
5. Credits: Yale BSC (Hoffleit & Warren); ESA/Gaia/DPAC CC BY-SA 3.0 IGO (A. Moitinho); photo credits per image.

Limits: the full Moon doesn't yet brighten the sky; no atmospheric extinction or twinkling physics; planets are drawn as points (zoom layers can add photos).
