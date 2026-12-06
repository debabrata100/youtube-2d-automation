# Gahanarka: YouTube compliance checklist

Check **every video** (long episode and Short) against this list before it is scheduled. Facts were researched 17–18 Nov 2026. YouTube policies change, so re-check the linked policy pages every few months and update this file.

Supporting records: `docs/MUSIC_SOURCES.md`, `docs/VOICE_LICENSING.md`, `docs/brand/ARKA.md`, `publishing/README.md`, and the project docs "second-channel-niche-analysis" and "silent-comedy-channel-monetization-plan".

## The rules behind the checklist (what we learned)

1. **Inauthentic content policy.** It replaced "repetitious content" in July 2025 and was clarified in July 2026. Content that is mass-produced, repetitive or template-based can't be monetized, and YouTube judges the **whole channel**. Using AI tools is allowed. Obviously fictional animation is outside the policy's scope. The risks are identical formats, recycled title templates and full automation without human oversight.
2. **AI personas on sensitive topics** (health, finance) can't be monetized. Science explainers aren't a sensitive topic. Never give medical or money advice in Arka's or the narrator's voice.
3. **AI voice.** YouTube does not ban AI narration. A generic synthetic voice needs **no** "altered or synthetic content" label; that label is for realistic impersonation of a real person. We still say "Narration voiced with AI (ElevenLabs)" in every description.
4. **ElevenLabs licence.** Commercial use needs a **paid plan active at the moment the audio is generated**. The free plan has no commercial rights. We have been on Starter since 15 Nov 2026 (see `VOICE_LICENSING.md`).
5. **Music.** Use only YouTube Audio Library tracks marked "YouTube Audio Library License" (no attribution), or a documented paid licence. Avoid "Creative Commons Attribution" tracks unless the credit line goes in the description. All 15 tracks in `assets/music/` were verified (see `MUSIC_SOURCES.md`).
6. **Images.** NASA images are generally free to use, but credit them in the description. For JPL images, use JPL's exact credit line, "Courtesy NASA/JPL-Caltech", with the PIA number (JPL Image Use Policy, checked 6 Dec 2026). Never use other channels' frames, film or TV stills, or branded characters.
7. **Characters.** Arka is our original character, drawn by our own code (`docs/brand/ARKA.md`). AI-generated images can't be copyrighted in the US, and India requires human authorship. So draw Arka with our renderer and use AI only for backgrounds and effects.
8. **No copying competitors.** Don't remake a video another channel is known for in a similar style. Example: The Paint Explainer's "dying on every planet", which is why we skipped that topic. Our angle must add something, such as myth-busting with sources.
9. **Made for Kids.** Cartoons are **not** automatically for kids. Keep "No, it's not made for kids" and adult-facing titles, descriptions and tags. Never tag for kids.
10. **Advertiser-friendly topics.** Death and danger are fine when educational and non-graphic. No gore, no self-harm, no real-person tragedies, no politics. A yellow icon means limited ads, not a ban; ask for a human review if it seems wrong.
11. **Partner Program bar.** From 1 Feb 2027 new applicants need 1,000 subscribers plus **8,000 long-form watch hours in 12 months** (or 20M Shorts views in 90 days). Shorts don't count toward watch hours, so long episodes of **8–15 min** carry the channel.
12. **Fact accuracy.** Every claim is sourced in the episode's fact-check table. Uncertain science is hedged ("in their simulations", "could"). Myths are named as myths.
13. **Repetition (the old "repetitious content" rule).** It is now part of the inauthentic content policy (rule 1) and is judged across the whole channel, with no published threshold. A consistent style and a recognizable series are fine. What isn't fine: fill-in-the-blank videos, the same structure every time, trimmed clips posted as new Shorts, or a channel made mostly of compilations. Each video needs its own substance: a new topic, a new angle and new visuals.
14. **Looking like an AI clone (added 23 Nov 2026).** About 13 Nov 2026, YouTube demonetized **The Paint Explainer** (about 2M subscribers, our original style reference) for "generic or repetitive content", and denied the appeal within half a day. Their own explanation: YouTube is flooded with mass-produced AI copies of their stick-figure style, and their AI voiceover likely made the automated system mistake them for a clone. They had a human artist, an editor and script version history as proof, and it still wasn't enough on appeal. (Their video ZIl4S9piTEw and X post, 13 Nov 2026.) **We share both triggers** (AI voice and the stick-figure look) and have weaker human-craft evidence: code-rendered visuals, a pipeline literally named "automation", and high volume (5 episodes + 12 Shorts in about three weeks, several Shorts cut from one episode with similar titles). We aren't monetized yet, so nothing can be lost today, but the **Partner Program application review** judges the whole channel. The section "Not looking like an AI clone" below lists what we do about it.

## Checklist (copy into each episode's publishing file and tick)

### Content and originality
- [ ] Script written and approved by Debabrata (a human); every claim has a source in `stories/<id>-script.md`.
- [ ] Topic and angle are not a remake of a well-known competitor video in the same style.
- [ ] No medical, financial or legal advice; no AI persona speaking on health or finance.
- [ ] No graphic violence, gore, self-harm or politics; any death or danger is educational and non-graphic.
- [ ] Visuals are made for this video (unique shots, not reused scenes); at least one new animated idea.

### Assets and licences
- [ ] Narration generated while a **paid** ElevenLabs plan was active; request IDs recorded.
- [ ] Every music track is listed in `docs/MUSIC_SOURCES.md` with the "YouTube Audio Library License" (or a documented licence).
- [ ] Photos are NASA/ESA or otherwise public domain or licensed; credits are in the description.
- [ ] Arka is drawn from our own renderer; no AI-generated Arka in the video.
- [ ] No third-party characters, logos, brand names or film or TV material.

### Packaging (title, thumbnail, description)
- [ ] Title written by hand for this video (not a recycled template); a promise the video keeps.
- [ ] Title is **50 characters or less**, so it isn't cut off with "…" on phones.
- [ ] The first 5 seconds confirm the title and thumbnail's promise (no slow build-up).
- [ ] Thumbnail designed individually; it differs from the last 10 uploads.
- [ ] Description includes sources, image credits and "Narration voiced with AI (ElevenLabs)"; the channel footer is present.
- [ ] Tags relevant; none aimed at children.
- [ ] **Every video link is copied, never retyped.** Take the video ID from the Studio address bar or the page text (copy/paste or read it as text), never from a screenshot: `I`/`l`, `0`/`O` and `1`/`l` look the same in YouTube's font. After saving, open each `youtu.be/` link once and check it reaches the right video, and run `grep -o 'youtu.be/[A-Za-z0-9_-]*' publishing/*.md` to match the IDs against the Studio content list. (19 Nov 2026: Ep 4's ID `ZbEeo3Xx0Iw` was read from a screenshot as `…0lw` and went into the trailer description as a broken link.)

### Repetition check (compare with the last 5 uploads)
- [ ] The topic is new; if it's part of a series ("every moon", "what if X disappeared"), this episode answers a genuinely different question with different facts, not a swapped noun.
- [ ] The structure differs from the last episode in at least one visible way: a different cold open, chapter shape, recurring device or ending.
- [ ] Arka's jokes are new lines, not a repeated catchphrase in the same spot (one signature sign-off is fine).
- [ ] The ending's "Arka's next question" uses new wording and a new picture, and teases an episode whose script is at least drafted (see `docs/CONTENT_PLAN.md`).
- [ ] At least one new drawing piece, scene type or animated idea that previous videos didn't have.
- [ ] Music isn't the identical track list in the identical order as the previous episode.
- [ ] Each Short has its own hook, its own 9:16 layout and its own ending; it is not a trimmed clip of the long episode.
- [ ] Compilations are at most 1 in 4 long uploads, only of our own content, with new connecting material.
- [ ] Title and thumbnail don't follow the same template as the previous 3 uploads.

### Real-data and Gaia Sky Shorts: every one looks new (added 6 Dec 2026)
We now make Shorts from real data (Gaia Sky renders, computed orbits, NASA images). The same tools make it easy to repeat ourselves, and a run of near-identical shots is exactly what the inauthentic content policy (rules 1 and 13) targets. Check against the log below before building the visuals:
- [ ] **A different main picture from the last 3 real-data Shorts.** Not the same hero asset as the main shot (for example, the NASA PIA10748 Milky Way was in both Shorts 27 and 28; don't use it as a main shot again until at least 3 other Shorts have gone out).
- [ ] **A different camera idea.** Rotate between a zoom-out flight, an orbit around an object, tracking a moving object, a fixed view while time runs, a split-screen comparison and a ground (sky) view. Never the same move as the previous real-data Short.
- [ ] **A different ending device.** Not the same "push into the Sun" or "YOU ARE HERE" ending twice in a row.
- [ ] **At least one new visual idea** we've never used (a new data set, object, view, or computed effect).
- [ ] **Description says what's real and what's computed:** "computer visualisation made with Gaia Sky / our own code (not camera footage)", with the data credit "ESA/Gaia/DPAC" and texture credits.
- [ ] **Add the Short to the log** below when it's final.

Licences confirmed 6 Dec 2026:
- Gaia Sky: material produced with it is CC BY (credit "Gaia Sky (Toni Sagristà, ARI/ZAH, Heidelberg University)" is optional but we give it); the software is MPL 2.0.
- Gaia data: "open and free to use, provided credit is given to 'ESA/Gaia/DPAC'".
- Earth textures from Gaia Sky's data packs: NASA Visible Earth (public domain) and Solar System Scope (CC BY 4.0, credit needed). Still to confirm: the exact file the high-res pack uses for Earth.

**Visual variety log (real-data Shorts)**

| Short | Main picture | Camera idea | Ending device | Hero assets |
|---|---|---|---|---|
| 27 This Is How Small We Are | Gaia Sky flight, Earth → Moon → Sun → stars | Continuous zoom-out flight | Galaxy zoom-out, "YOU ARE HERE" on the Sun | Gaia Sky flight; NASA PIA10748 Milky Way |
| 28 How We REALLY Move Through Space | Computed helix (myth → real), Gaia Sky Earth | Sun-following side view with time running; orbit around Earth; galaxy shown whole (centred on the galaxy, no zoom from the Sun) | A gold "US" dot travels one lap, then a push into the Sun loops to frame 0 (changed 6 Dec so it doesn't repeat 27's "YOU ARE HERE" ending) | Own helix renderer; Gaia Sky Earth orbit; NASA PIA10748 Milky Way (now rested until 3 other real-data Shorts) |

### Not looking like an AI clone (added 23 Nov 2026, see rule 14)
- [ ] **Our own look leads:** Arka (gold suit) and the night-gold, colour-per-concept style lead the video and the thumbnail. No plain white page with a generic stick figure as the main look; that is now the AI-clone look.
- [ ] **Honest wording about how it's made:** never claim "drawn by hand" (our visuals come from our own animation code). Use wording like "hand-drawn style, made with our own animation tools" in the channel promise, the About page and descriptions. The description footer has a short "How this video was made" note: research and script by Debabrata with AI assistance, every fact sourced; animation made with our own code; narration voiced with AI (ElevenLabs).
- [ ] **Shorts from one episode don't share a title shape** (not three titles starting "If the Sun Disappeared…"); each has its own angle in the title.
- [ ] **No bursts** *(proposed 23 Nov, Debabrata to confirm)*: about 1 long episode + 2–3 Shorts a week, and at most 2 Shorts a week from the same episode.
- [ ] **Proof pack kept for every episode** (not uploaded): script drafts showing Debabrata's edits (git history), the fact-check table, review notes, and one short screen recording of Debabrata reviewing or directing the cut. Suggested place: `publishing/proof/<NN>/`. This is the evidence an appeal or Partner Program review would need on day one.
- [ ] *(Optional, Debabrata's call)* One clearly human element now and then: an own-voice segment, or a behind-the-scenes Short showing how an episode is made.

### Studio settings at upload
- [ ] Audience: **No, it's not made for kids**. Age restriction: No.
- [ ] Altered or synthetic content: **No** (non-realistic animation, or a computed visualisation of real data like Gaia Sky, plus a generic AI narrator). Switch to Yes if a video ever shows realistic *generative-AI* footage of a real place or event, or imitates a real person's voice. Disclosing doesn't limit reach or monetisation, so when unsure, Yes is the safe choice.
- [ ] Paid promotion: No (unless sponsored).
- [ ] Category: Science & Technology; playlist set; captions (SRT) uploaded.
- [ ] YouTube's copyright check in Studio passed before scheduling.
- [ ] Related video (Shorts) or end screen (long) points to the right video.
- [ ] When this episode is the one the previous episode teased, switch the previous episode's end-screen video to this one once it's public.
- [ ] **Cards at callback moments (long episodes):** wherever the narration mentions an earlier episode ("as we saw in our Moon episode"), add a card to that episode at that second. Up to 5 cards per video; never in the first 15 s.
- [ ] **File name carries the title words** (`how-you-would-die-on-every-moon.mp4`, not `final_v3.mp4`). A small signal at most, but free.

### Launch day (from Chiamaka Okoli's "6 things after every upload", checked 22 Nov 2026)
- [ ] **Community post for every long episode at launch:** one curious hook line (a question from the episode, not "new video out!"), one of **our own drawings** (Arka or a key frame, not the thumbnail, which crops badly in posts), and the link. Optional for Shorts. Subscribers don't all get upload notifications, so this is the second chance to reach them. Ask Debabrata before posting (public action).
- [ ] Post goes live within the first hour after the episode does; reply to the first comments that day.
- [ ] Ignore the myths in that video: "the algorithm reads the file name, not the title or thumbnail", "private for 2 h teaches the algorithm keywords", "monetize in 30 days". Packaging (title + thumbnail CTR) and the first minute's retention decide reach.

### Quality over schedule
- [ ] If an episode isn't good enough by its slot, skip the week instead of publishing something weaker (one late episode costs less than a weak one).
- [ ] The episode's publishing file records **one thing we improved** compared with the previous episode.

### Channel health (monthly)
- [ ] Long-form watch hours tracked toward 8,000; long episodes of 8–15 min.
- [ ] Upload pace steady (about one long episode a week plus Shorts); no flooding.
- [ ] No Community Guidelines strikes; any yellow icons reviewed.
- [ ] Production records kept (script, fact-check, storyboard commit, narration IDs), which serve as evidence for an appeal.
- [ ] Before applying to the Partner Program: review the last 30 uploads as a reviewer would (do they look templated? is the human work visible?), and have the proof packs ready.
