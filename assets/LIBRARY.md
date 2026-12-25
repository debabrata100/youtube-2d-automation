# Asset library: reference sheet

Downloaded media lives here so it never has to be downloaded again. **The media files are git-ignored** (licences, size); only this sheet is committed. When you add a download, add a row here: file, what it shows, source page, licence and credit line, and where it was used.

**Where the files are (since 14 Dec 2026):** `assets/footage/` is a link to the 1 TB SSD, `/Volumes/Gahanarka-SSD/footage/`. The same goes for `jobs/` (renders, narration takes), `~/Downloads/gahanarka-upload/` and `~/Documents/sample-videos/`. Paths in this sheet are unchanged, but **the SSD must be plugged in** to render, upload or open any footage. `assets/music`, `assets/sfx`, `assets/nasa` and the other folders stay on the Mac. Gaia Sky saves frames to `/Volumes/Gahanarka-SSD/gaia-frames/`.

Licence quick rules:
- **NASA** (svs.gsfc.nasa.gov, science.nasa.gov, earthobservatory): public domain. Credit on screen anyway.
- **ESO / ESA / Webb (esawebb)**: CC BY 4.0. A visible on-screen credit is required, plus "modified (zoomed/graded)" in the description. ESO videos carry music that is **not** covered: always mute it.
- **EHT** (via ESO release eso2208): CC BY 4.0.
- **Pexels**: free, no attribution required (we credit "Pexels" on screen anyway). No logos or recognisable trademarks in the frame.
- **YouTube Audio Library**: free in any video, including monetised ones. Check the licence column in Studio: the tracks below all say "no attribution required" (checked 13 Dec 2026).

To render long video 1 on the Mac, point the scripts at this folder:
`LV1_ASSETS=assets/footage/lv1`

## Footage and stills: `assets/footage/lv1/`
| File | What it shows | Source | Licence / on-screen credit | Used in |
|---|---|---|---|---|
| 20378_GRB_Sequence_1080.mp4 | Giant star collapsing, gamma-ray burst jet | https://svs.gsfc.nasa.gov/20378 | NASA's Goddard Space Flight Center Conceptual Image Lab | LV1 1:07, 1:44, 2:04 |
| SN_HQ_Full_1080_V001.mp4 | Supernova explosion | https://svs.gsfc.nasa.gov/20413 | NASA's Goddard Space Flight Center Conceptual Image Lab | LV1 1:10, 1:16 |
| BH_AccretionDisk_Sim_360_wide_16x9_1080.mp4 | Black hole with accretion disc (simulation) | https://svs.gsfc.nasa.gov/13326 | NASA's Goddard Space Flight Center / Jeremy Schnittman | LV1 cold open, 3:16–3:23, 3:50 |
| JWST_SAG_A_STAR_FINAL_WIDE.mp4 | Sgr A* flares (animation) + real Webb NIRCam data | https://svs.gsfc.nasa.gov/14787 | NASA, ESA, CSA, Webb / NASA's Goddard Space Flight Center. **Burned-in "Animation"/"NIRCam Data" labels: removed by `coldopen.unlabel()`** | LV1 0:13–0:18, 3:44–3:48 |
| 5174x4469.jpg | Milky Way nuclear star cluster (Hubble, infrared) | https://science.nasa.gov/asset/hubble/milky-way-nuclear-star-cluster | NASA, ESA, Hubble Heritage Team (STScI/AURA); T. Do, A. Ghez (UCLA) | LV1 3:04, 4:00 |
| MilkyWayZONES_Final.jpg | Galactic habitable zone infographic | https://svs.gsfc.nasa.gov/15047 | NASA's Goddard Space Flight Center (2026) | LV1 1:38 |
| iss066e086970_lrg.jpg | Earth's limb with a crescent Moon (ISS) | https://earthobservatory.nasa.gov/images/150240/ | NASA (ISS066-E-86970) | LV1 1:18 ozone |
| Hubble_M31Mosaic_2025_10552x2468_STScI-….jpg | Andromeda, Hubble 2025 mosaic | https://science.nasa.gov (Hubble Andromeda 2025 mosaic, STScI) | NASA, ESA, B. Williams (Univ. of Washington) | LV1 4:14 |
| eso1403a.tif (4K PNG copy: `assets/lv1/eso1403a-4k.png`) | Lagoon Nebula | https://www.eso.org/public/images/eso1403a/ | ESO/VPHAS+ team, CC BY 4.0 | LV1 Step 1, Lagoon sky, future supernovae |
| eso1242a.tif | VISTA infrared mosaic of the galactic centre | https://www.eso.org/public/images/eso1242a/ | ESO/VVV Survey/D. Minniti, CC BY 4.0 | LV1 cold open title, 2:30 |
| eso1242c.tif | Galactic centre, visible vs infrared | https://www.eso.org/public/images/eso1242c/ | ESO/VVV Survey/D. Minniti/Serge Brunier, CC BY 4.0 | LV1 2:24–2:28 |
| eso0949i.tif | Visible vs infrared close-up | https://www.eso.org/public/images/eso0949i/ | ESO/VISTA, CC BY 4.0 | spare |
| eso1825g.mp4 | S2 orbit animation | https://www.eso.org/public/videos/eso1825g/ | ESO/L. Calçada/spaceengine.org, CC BY 4.0 (**music muted**) | LV1 3:32 |
| eso1825d.mp4 | Real GRAVITY time-lapse of S2 | https://www.eso.org/public/videos/eso1825d/ | ESO/GRAVITY Collaboration, CC BY 4.0 (**music muted**) | LV1 3:36 |
| eso2208-eht-mwa.tif | First image of Sgr A* | https://www.eso.org/public/images/eso2208-eht-mwa/ | EHT Collaboration, CC BY 4.0 (ESO release eso2208) | LV1 3:12, 3:24 |
| nasa/svs-4851/starmap_2020_16k_gal.exr (8K log copy `starmap_8k_log8.png`; renderer sky `jobs/v34-bh/sky8k.skf2`) | Deep Star Maps 2020, galactic coordinates, 16K (Gaia DR2 + Hipparcos/Tycho) | https://svs.gsfc.nasa.gov/4851 | NASA/Goddard Space Flight Center Scientific Visualization Studio. Gaia DR2: ESA/Gaia/DPAC | LV2 v3.4 black hole sky (kerr.c) |
| weic2209a.tif | Webb's first deep field | https://esawebb.org/images/weic2209a/ | NASA, ESA, CSA, STScI | LV1 4:16 |
| potw1045a.tif | VLT laser aimed at the galactic centre | https://www.eso.org/public/images/potw1045a/ | ESO/Yuri Beletsky, CC BY 4.0 | LV1 4:17 |
| binoculars-blue-hour_pexels-9127873.mp4 | Person with binoculars at blue hour | https://www.pexels.com/video/9127873/ | Pexels | LV1 1:05 |
| group-stargazing-tower_pexels-3779849.mp4 | People stargazing on a wooden tower | https://www.pexels.com/video/3779849/ | Pexels | LV1 1:20 |
| star-trails-moonrise_pexels-18184370.mp4 | Star trails | https://www.pexels.com/video/18184370/ | Pexels | LV1 2:12 |
| photos/towers-park-people_pexels-14894521.jpg | ~20-storey residential towers above a park with people (photo by Zain Ali, @zaktech90) | https://www.pexels.com/photo/14894521/ | Pexels | LV3 v3.4: 2024 YR4 vs a 20-storey building (0:42, 2:18) |
| city-night-aerial_pexels-9709108.mp4 | City at night from the air | https://www.pexels.com/video/9709108/ | Pexels | LV1 2:44 |
| city-dusk-to-night-timelapse_pexels-10161903.mp4 | City from dusk to night | https://www.pexels.com/video/10161903/ | Pexels | LV1 4:22 |
| telescope-silhouette-twilight_pexels-9121282.mp4 | Man by a telescope, silhouette | https://www.pexels.com/video/9121282/ | Pexels | LV1 4:18 |
| rooftop-gathering_pexels-32284758.mp4 (1080p) | Friends on a city rooftop at dusk (aerial) | https://www.pexels.com/video/dusk-rooftop-gathering-in-urban-skyline-32284758/ | Pexels | LV1 0:20 |
| boy-looking-up_pexels-7476131.mp4 (1080p) | Boy looking up at the stars | https://www.pexels.com/video/boy-looking-up-at-the-stars-7476131/ | Pexels | LV1 1:33 |
| telescope-person_pexels-9121273.mp4 (1080p) | Person using a telescope at twilight | https://www.pexels.com/video/a-person-using-a-telescope-9121273/ | Pexels | LV1 3:57 |
| stargazing-milky-way_pexels-38929837.mp4 (1080p) | Stargazer under the Milky Way | https://www.pexels.com/video/stargazing-under-the-milky-way-night-sky-38929837/ | Pexels | LV1 4:24 |

Full-resolution originals of the last four (4K / 1440p) are in `assets/footage/originals/`.

Wanted but not downloaded yet: Pexels "boy pointing up at the stars" https://www.pexels.com/video/boy-pointing-up-at-the-stars-7476130/

## Music: `assets/music/` (YouTube Audio Library, no attribution required)
Measured on 13 Dec 2026 (key, pulse clarity 0–1, bass share below 120 Hz). Rule: curiosity needs pulse; danger needs a minor key and bass; wonder only where the story is wonder.

| File | Track (artist) | Key | Pulse | Bass | Mood / where it works |
|---|---|---|---|---|---|
| 10-curio-majestic-12.mp3 | Majestic-12 (Alex Jones / Xander Jones) | F minor | 0.68 | 0.60 | Mystery pulse. LV1 cold open |
| 10-curio-between-the-spaces.mp3 | Between The Spaces (The Soundlings) | D minor | 0.88 | 0.63 | Investigative pulse. LV1 Steps 1–2 |
| 10-curio-theres-something-more.mp3 | There's Something More (The Soundlings) | A minor | 0.66 | 0.64 | Driving curiosity. LV1 from "Then, in 2021" |
| 10-curio-outside-the-universe.mp3 | Outside the Universe (Joel Cummins, Kris Myers, Andy Farag) | A major | 0.57 | 0.53 | Bright electronic drive. Spare |
| 11-danger-ancient-civilisations.mp3 | Ancient Civilisations (Alex Jones / Xander Jones) | G minor | 0.52 | 0.79 | Heavy, dark build. LV1 Step 3 |
| 11-danger-deep-space-sector-9.mp3 | Deep Space Sector 9 (Ezra Lipp) | G minor | 0.53 | 0.79 | Danger build to a peak. LV1 Step 4 |
| 11-danger-cosmic-nightmares.mp3 | Cosmic Nightmares (Jimena Contreras) | – | 0.47 | 0.71 | Steady dread. Spare |
| 11-danger-in-battery.mp3 | In Battery (Density & Time) | – | 0.74 | 0.19 | Tense pulse. Spare |
| 6-space-singularity.mp3 | Singularity (The Grey Room / Density & Time) | F minor | 0.42 | 0.26 | Weight, flares. LV1 3:23–3:55 |
| 9-home-red-shift.mp3 | Red Shift | C minor | 0.54 | 0.02 | Emotional ending. LV1 home |
| 6-space-event-horizon.mp3 | Event Horizon | F major | 0.47 | 0.08 | Wonder (too airy for danger) |
| 8-space-laniakea.mp3 | Laniakea | E♭ major | 0.67 | 0.01 | Bright shimmer, wonder only |
| 8-space-spaghettification.mp3 | Spaghettification | G major | 0.18 | 0.01 | Flat wall; avoid for danger |
| 4-tense-a-false-vacuum-decay.mp3 | False Vacuum Decay (The Grey Room / Density & Time) | A♭ major | 0.51 | 0.29 | One big hit at 17.9 s |
| 9-drone-aether.mp3 | AETHER (Density & Time) | D minor | 0.24 | 0.04 | Drone bed |
| 7-space-rapid-unscheduled-disassembly.mp3 | Rapid Unscheduled Disassembly (The Grey Room / Density & Time) | D minor | 0.39 | 0.04 | Slow tension |
| Other files (1-curious-*, 2-playful-*, 3-eerie-*, 4-tense-b-standoff, 5-uplifting-*, 9-space-pulsar, 9-home-b-kayak) | Earlier Shorts picks | – | – | – | Not measured yet |
| 12-lv2-lark-in-the-dark.mp3 | Lark in the Dark (Dan "Lebo" Lebowitz, Tone Seeker) | D minor | 117 bpm, strong (perc 0.34) | 0.79 | Curious pulse: LV2 cold open |
| 12-lv2-fifth-quadrant.mp3 | The Fifth Quadrant (Dan "Lebo" Lebowitz, Tone Seeker) | D minor | 129 bpm | 0.64 | Driving, same key as Lark: LV2 GPS + space station |
| 12-lv2-haunted-forest.mp3 | Haunted Forest (TrackTribe) | dark ambient | 103 bpm, weak | 0.66 | Deep drone: LV2 black hole |
| 12-lv2-spacetime-blues.mp3 | Spacetime Blues (Loopop) | C minor | slow | 0.23 | Sad, soft: LV2 "your friends are in their eighties" |
| 12-lv2-commander-impulse.mp3 | Commander Impulse (DivKid) | G minor | 99 bpm | 0.78 | Dip at 80-100 s, loud 110-130 s: LV2 particle ride build |
| 12-lv2-ripples-in-time.mp3 | Ripples In Time (Asher Fulero) | E minor | builds slowly | 0.18 | Warm resolve: LV2 ending |
| 12-lv2-from-whence-we-came.mp3 | From Whence We Came (Dan "Lebo" Lebowitz, Tone Seeker) | B-flat major | steady | 0.43 | Inspirational: spare |

## Sound effects: `assets/sfx/` (YouTube Audio Library unless noted)
| File | Sound | Notes | Used in |
|---|---|---|---|
| rake-swing-whoosh-hall.mp3 | Swing whooshes | Clean swing at 3.45–4.65 s | LV1 title and step cards |
| big-explosion-distant.mp3 | Deep distant boom | Onset at 0.88 s; bass 0.87 | LV1 step cards, title, GRB, collapse |
| big-explosion-cut-off.mp3 | Big explosion | Sharp onset | LV1 supernova 1:15 |
| thunder-crack.mp3 | Thunder crack | Use as a space "crack", low level | LV1 GRB 2:04, flare clock |
| distant-thunder.mp3 | Long distant rumble (32 s) | Peak at 3.9 s, then decays | LV1 under Step 4 |
| rolling-thunder.mp3 | Rolling thunder | | spare |
| machine-rumble.mp3 | Steady machine rumble (10 s) | Mid-low drone, little bass | spare |
| clock-ticking.mp3 | Household clock ticking (8 s) | Low, bassy tick: keep it quiet | LV1 flare clock 3:48 |
| outdoor-suburb-ambience.mp3 | Night suburb with insects | Quiet stretch 39–92 s | LV1 rooftop moments |
| outdoor-summer-ambience.mp3 | Summer outdoor ambience | | spare |
| audio-library/*, pixabay/* | Cartoon and comedy effects, laughs, screams | Pixabay licence for `pixabay/` | Earlier Shorts |

| beeper-emergency-call.mp3 | Emergency beeper | Sounds like an alarm; not used for checklist ticks | spare |

## NASA photos: `assets/nasa/`
Earlier Shorts' NASA/JPL/Apollo photos (public domain). The originals from `Downloads/nasa-photos` are copied here.

| File | What it shows | Source | Licence / on-screen credit | Used in |
|---|---|---|---|---|
| moon-photos/nasa-not-so-super-moon.webp | Full Moon, NASA's "not-so-super" side of the supermoon comparison (630 px web copy, disc cropped) | https://science.nasa.gov/moon/what-is-a-supermoon/ | NASA (public domain) | Short 32 research only: measures ~8% smaller than the supermoon image, not the 14% extreme |
| moon-photos/nasa-supermoon.webp | Full Moon, NASA's supermoon side of the same comparison (630 px web copy) | https://science.nasa.gov/moon/what-is-a-supermoon/ | NASA (public domain) | Short 32 research only |

## Long video 2 (time dilation): `assets/nasa/lv2/`, `assets/footage/lv2/` (downloaded 14 Dec 2026)
| File | What it shows | Source | Licence / on-screen credit | Used in |
|---|---|---|---|---|
| nasa/lv2/sdo-sun-hmi-visible-4096.jpg | The Sun in visible light (HMI intensitygram), 14 Dec 2026 | https://sdo.gsfc.nasa.gov/assets/img/latest/latest_4096_HMIIC.jpg | NASA/SDO (public domain) | LV2 Sun true scale, redshift |
| nasa/lv2/sdo-sun-aia304-4096.jpg | The Sun at 304 Å (red, the chromosphere), 14 Dec 2026 | https://sdo.gsfc.nasa.gov/assets/img/latest/latest_4096_0304.jpg | NASA/SDO | LV2 "hover above the surface" |
| nasa/lv2/sdo-sun-aia171-4096.jpg | The Sun at 171 Å (gold corona loops), 14 Dec 2026 | https://sdo.gsfc.nasa.gov/assets/img/latest/latest_4096_0171.jpg | NASA/SDO | LV2 2:13 |
| nasa/lv2/esa-hubble-heic0516a-sirius-ab.jpg | Sirius A with tiny Sirius B lower left (Hubble, 2005) | https://esahubble.org/images/heic0516a/ | NASA, ESA, H. Bond (STScI) and M. Barstow (University of Leicester) | LV2 Sirius B |
| nasa/lv2/nasa-iss069e020459.jpg | NICER on the space station (13 Jun 2023) | https://images.nasa.gov/details/iss069e020459 | NASA | LV2 NICER |
| nasa/lv2/nasa-iss068e068975.jpg | Space station over the Atlantic (6 Mar 2023) | https://images.nasa.gov/details/iss068e068975 | NASA | LV2 trip 1 |
| footage/lv2/nasa-iss-airglow-GSFC_20180124_m12825.mp4 | Time-lapse from the space station: city lights and airglow | https://images.nasa.gov/details/GSFC_20180124_m12825_ISS_Airglow | NASA's Goddard Space Flight Center | LV2 trip 1 |
| footage/lv2/nasa-pulsar-simulation-GSFC_20181010_m13058.mp4 | Pulsar animation and simulation (first ~30 s: a pulsar with beams) | https://images.nasa.gov/details/GSFC_20181010_FERMI_m13058_Pulsar4K | NASA's Goddard Space Flight Center | LV2 trip 4 |
| footage/lv2/desert-stars-timelapse_pexels-29408930.mp4 | Desert dusk-to-night time-lapse (the download was named 12665405_2088_720_60fps.mp4: check the Pexels ID) (looks rendered in the middle; use 18-26 s) | https://www.pexels.com/video/29408930/ | Pexels | LV2 cold open, particle |
| footage/lv2/elderly-couple-walking_pexels-5642849.mp4 | Elderly couple walking, seen from behind | https://www.pexels.com/video/5642849/ | Pexels | LV2 "friends in their eighties" |
| nasa/lv2/usnavy-nts2-satellite-1977.jpg | NTS-2 (Timation IV), the first GPS test satellite, 1977, in the lab | https://commons.wikimedia.org/wiki/File:Navigation_Technology_Satellite_%E2%80%93_II.jpg | U.S. Navy (Naval Research Laboratory), public domain | LV2 "In 1977" |
| footage/s33-closest-moon/hand-clip-VID20261213215450.mp4 | Debabrata's own hand against black, filmed on his phone 13 Dec (Short 33's Moon-at-arm's-length shot) | own footage | Debabrata (own) | Short 33 |
| footage/lv2/phone-maps.mp4 | Debabrata's phone with Google Maps open, 2 s, cut from VID-20261214-WA0008 (account picture blurred, ends before the zoom into the town), phone centred on a darkened blur | own footage | Debabrata (own) | Long video 34 (1:17) |
| footage/lv2/phone/VID-20261214-WA0008.mp4 | Original of the phone-map clip (shows the account picture and zooms to the home town: never use unedited) | own footage | Debabrata (own) | source only |
| footage/lv2/phone/VID20261214103719.mp4 | Debabrata's foot taking a step (tested for 34's opening, not used: floor and second leg in shot) | own footage | Debabrata (own) | spare |
| footage/s33-closest-moon/VID20261214174141.mp4 | Debabrata pointing at the night sky, filmed for Short 33 (not for 34) | own footage | Debabrata (own) | Short 33 |

Our renders for LV2 (not in git; remake with `scripts/relativity`): bhA.mp4 / bhB.mp4 (`bh` + `bhshade`), ns_off/ns_on/ns_full.ppm (`bh` with a star). For the LV2 Shorts: bhV.mp4, the black hole upright for phones (`BH_CACHE=v.cache bhr 1080 1920 16 84 58 25 sky4k.ppm v.ppm 3 12 1.0 1 4300 0`, then `bhshade v.cache 0.7 0 0.5 1080 -` piped to ffmpeg at 30 fps).

| lv3/video_composite_1080p10.mp4 | The real 17 Mar 2013 lunar impact flash (telescope video registered to a Moon visualization), 10 fps | https://svs.gsfc.nasa.gov/4242 | NASA Marshall Space Flight Center (Meteoroid Environment Office) / NASA's Scientific Visualization Studio (public domain) | LV3 0:00, 1:05 |
| lv3/Lunar_Bright_Flash_March_17_2013.mov | The 2013 flash: NASA's video segment | https://svs.gsfc.nasa.gov/11806 | NASA/MSFC (public domain) | LV3 (spare) |
| lv3/from_earth_1080p30.mp4 | Visualization of the 2013 impact as seen from Earth | https://svs.gsfc.nasa.gov/4242 | NASA's Scientific Visualization Studio (public domain) | LV3 (spare) |
| lv3/March_17_crater_before.png | LRO image of the site before the 2013 impact | https://svs.gsfc.nasa.gov/11806 | NASA/GSFC/Arizona State University | LV3 1:10 |
| lv3/March_17_crater_after.png | LRO image of the new 18 m crater after the 2013 impact | https://svs.gsfc.nasa.gov/11806 | NASA/GSFC/Arizona State University | LV3 1:10 |
| lv3/March_17_crater_processed.png | LRO before/after ratio image of the 2013 crater and its ejecta | https://svs.gsfc.nasa.gov/11806 | NASA/GSFC/Arizona State University | LV3 (spare) |
| lv3/March_17_Crater_LROC_mosaic_clean.jpg | LROC mosaic around the 2013 crater (no labels) | https://svs.gsfc.nasa.gov/11806 | NASA/GSFC/Arizona State University | LV3 (spare) |
| lv3/lroc_color_16bit_srgb_4k.tif | CGI Moon Kit: LRO colour map of the whole Moon, 4096x2048 equirectangular | https://svs.gsfc.nasa.gov/4720 | NASA's Scientific Visualization Studio (public domain) | LV3 Moon globe (moonlib) |
| lv3/ldem_16_uint.tif | CGI Moon Kit: LOLA height map, 16 px/degree | https://svs.gsfc.nasa.gov/4720 | NASA's Scientific Visualization Studio (public domain) | LV3 Moon globe relief |
| lv3/webb_2024YR4_nircam_miri.png | Webb's NIRCam and MIRI images of asteroid 2024 YR4 (8 Mar 2025), 3015x2009 collage | https://science.nasa.gov/asset/webb/asteroid-2024-yr4-nircam-and-miri/ | Image: NASA, ESA, CSA, STScI, Andrew Rivkin (APL) | LV3 lines 2-3 (YR4) |
| lv3/world.topo.bathy.200412.3x5400x2700.jpg | Blue Marble: Next Generation with topography and bathymetry, December, 5400x2700 equirectangular | https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography-bathymetry | NASA Earth Observatory (Reto Stöckli) | LV3 line 21 "best seats" globe, Earth shots |
| lv3/NASA_lunar_impact_flash_locations_2015.pdf | Moser, Suggs et al., "Lunar Impact Flash Locations from NASA's Lunar Impact Monitoring Program" (NASA/TM-2015), Table 4: selenographic positions of 300 flashes | https://ntrs.nasa.gov/citations/20150021386 | NASA Marshall Space Flight Center, Meteoroid Environment Office | LV3 line 12 real flash map (plotted on the LRO colour map) |
| illustrations/lv3-dino/lv3-dino-herd-ai-v1.png | AI illustration: titanosaur-like sauropods walking along a misty moonlit river, Early Cretaceous plants, empty upper-left sky (1536x1024) | Generated 16 Dec 2026, OpenAI gpt-image-2 (high), spec thumbnails/lv3-dino-ai-v1.json + config/illustration-style-photoreal.json; prompt in the .prompt.json beside it | Ours (paid generation, about $0.165). Label on screen "AI ILLUSTRATION"; answer YouTube's altered/synthetic content question at upload | LV3 v4 rock 4 (Tycho, 108 million years ago) |
| illustrations/lv3-dino/lv3-dino-hunter-ai-v1.png | AI illustration: Acrocanthosaurus-like theropod among ferns at night, looking up to the upper left (1536x1024) | Same generation as above | Same as above | LV3 v4 rock 4: reaction to Tycho's flash |
| illustrations/lv3-dino/lv3-dino-drinkers-ai-v1.png | AI illustration: Tenontosaurus-like plant-eaters drinking at a moonlit lake (1536x1024) | Same generation as above | Same as above | LV3 v4 rock 4 (spare / cutaway) |

## Planet textures: `assets/textures/solar-system-scope/` (downloaded 20 Dec 2026, for LV6 Hanuman orrery scenes)
Source: https://www.solarsystemscope.com/textures/ — **CC BY 4.0** (use, adapt and share, also commercially). Credit in the description: "Planet textures: Solar System Scope (solarsystemscope.com), CC BY 4.0; modified (mapped onto spheres, relit)".

| File | What it shows | Used in |
|---|---|---|
| 2k_sun.jpg | Sun surface | LV6 |
| 2k_mercury.jpg | Mercury | LV6 |
| 2k_venus_surface.jpg, 2k_venus_atmosphere.jpg | Venus (surface; cloud tops) | LV6 |
| 2k_earth_daymap.jpg | Earth day map | LV6 |
| 2k_moon.jpg | Moon | LV6 |
| 2k_mars.jpg | Mars | LV6 |
| 2k_jupiter.jpg | Jupiter | LV6 |
| 2k_saturn.jpg, 2k_saturn_ring_alpha.png | Saturn and its ring strip | LV6 |
| 2k_uranus.jpg | Uranus | LV6 |
| 2k_neptune.jpg | Neptune | LV6 |
| 2k_stars.jpg, 2k_stars_milky_way.jpg | Star background (with/without Milky Way) | LV6 |

## Long video 7 (Andromeda vs the Milky Way): `assets/footage/lv7/` (downloaded 22 Dec 2026)
| File | What it shows | Source | Licence / on-screen credit | Used in |
|---|---|---|---|---|
| pexels-5170522-mountain-ridge-dusk-4k.mp4 | Snowy mountain ridge in silhouette, low in frame, warm dusk glow on the horizon, Milky Way time-lapse above (6 s, 3840×2160, 30 fps). We keep the ridge and glow and replace the sky with our simulation | https://www.pexels.com/video/a-time-lapse-video-of-milky-way-5170522/ | Pexels licence (free, no attribution required); credit "Dmitry Varennikov / Pexels" in the description | LV7 sky shots (cold open, your-sky stages, final sky) |
| galaxies/eso1118a-ngc6744.jpg | NGC 6744, a near face-on spiral ESO calls a Milky Way look-alike (5312×4472). Stretched over our simulated Milky Way disc | https://www.eso.org/public/images/eso1118a/ | CC BY 4.0; credit "ESO" in the description | LV7 galaxy texture test (Milky Way) |
| galaxies/heic0602a-m101.jpg | M101 Pinwheel Galaxy, face-on, Hubble's most detailed spiral photo (15852×12392). Stretched over our simulated Andromeda disc | https://esahubble.org/images/heic0602a/ | CC BY 4.0; credit "ESA & NASA" in the description | LV7 galaxy texture test (Andromeda) |
