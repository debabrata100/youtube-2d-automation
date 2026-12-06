# 29 · Short: "Our Saptarishi Is Falling Apart" (Big Dipper star motions, Vashishtha and Arundhati)

Status: **scheduled** for Sat 12 Dec 2026, 19:30 IST, https://youtube.com/shorts/8aQx_U_XRR0. Uploaded 6 Dec (checks: no issues), English SRT uploaded, related video = Short 28, playlist Real Space, Explained. YouTube is generating AI dubs (20 languages, Hindi included): review the Hindi dub before 12 Dec, it may say the Sanskrit names better than the English take. Final cut 6 Dec 2026.
- Script: V5 (91/100 with the multi-version method), trimmed to 471 characters to fit the voice; Claude Doc
  "Short 29 · Our Saptarishi Is Falling Apart - Script V5" (script, fact check, risk plan).
- Voice: ElevenLabs, 1 request, 471 characters, request aexAoEcWypK7gTWldXeE; natural take 35.57 s, beats at its own line starts.
  "Arundhati" is slightly off in English; the on-screen label carries the name (pronunciation patch skipped).
- Length 37.3 s, 1080×1920; −14.4 LUFS, −2.1 dBTP.

Pipeline:
1. `scripts/gaiasky/flight-saptarishi.py` on the Mac (Gaia Sky): six segments A–F; E and F re-rendered to `assets/footage/saptarishi-ef`.
2. `scripts/gaiasky/composite-saptarishi.py`: glows, lines and star labels baked onto the real stars (picks the Gaia Sky image whose stars
   match camera.json, since Gaia Sky saves a frame or two late), timed by `assets/footage/saptarishi-timing.json`.
3. `scripts/authoring/plan-saptarishi.py` (captions, year counter, credits, music), rendered on the Mac with
   `config/caption-styles/shorts-low.json` → `jobs/sap-final-1`.

## Title (chosen from 5)
Our Saptarishi Is Falling Apart 🌌

Alternatives considered: "Our Saptarishi Won't Last Forever", "Arundhati Never Leaves Vashishtha" (overclaim), "The Big Dipper Is Breaking Up",
"Saptarishi in 100,000 Years".

## Description
The seven stars of the Saptarishi (the Big Dipper) look fixed, but each one is moving.

Five of them (Pulaha, Pulastya, Atri, Angiras and Vashishtha) belong to the Ursa Major Moving Group: they were born together roughly 400–500 million years ago, long before the first dinosaurs, and still travel through space as a group, about 80 light-years from us. Kratu (Dubhe, 123 light-years) and Marichi (Alkaid, 104 light-years) are not part of the group and move their own way, so the shape slowly bends. Run time back 100,000 years and the handle was long and straight; run it forward and the handle folds.

Vashishtha (Mizar) and the faint Arundhati (Alcor), the pair shown to newlyweds at many Hindu weddings, move together and stay side by side, still less than a full Moon's width apart 100,000 years from now. (They share the same motion through space; whether they orbit each other is still unproven.)

Star motions and distances: ESA's Hipparcos mission (van Leeuwen 2007 reduction); these stars are too bright for Gaia to measure. Past and future positions computed from those motions.

Credits
Visualisation: Gaia Sky (Toni Sagristà, ARI/ZAH, Heidelberg University)
Star data: ESA Hipparcos (Saptarishi stars); ESA/Gaia/DPAC (background stars, Gaia DR4)
Music: "Event Horizon" by The Grey Room / Density & Time (YouTube Audio Library)

How this video was made: research and script by Debabrata with AI assistance, every fact sourced; visuals are computer visualisations made with our own code and Gaia Sky (not camera footage); narration voiced with AI (ElevenLabs).

#saptarishi #bigdipper #space #shorts

## Pinned comment
Did you guess Vashishtha and Arundhati? 💫 Send this to a couple you know.

## Tags
saptarishi, saptarishi mandal, big dipper, ursa major, arundhati star, vashishtha arundhati, mizar and alcor, stars moving, constellations change, space facts, shorts

## Settings
- Not made for kids
- Science & Technology
- Altered or synthetic content: No (computed visualisation from real data; generic AI narration, disclosed in the description)
- Upload `captions-english.srt`
- Playlist "Real Space, Explained"
- Related video: "How We REALLY Move Through Space" (Short 28, xrh7tEQ7xCQ)

## Before publishing (checklist)
- [ ] Watch on a phone: top captions, year counter and labels clear of YouTube's bars.
- [ ] Space it at least a day from Short 27 (Wed 9 Dec).
- [ ] Music: same track as Short 27 ("Event Horizon"); acceptable, but next real-data Short uses a different track.
- [ ] First 24 h: read comments (religious-sensitivity watch from the risk plan), reply where useful.
- [ ] At 48 h and 7 days: stayed to watch %, average % viewed, last-second drop, subscribers per 1,000 views, views by country → `publishing/REGISTER.md`.
