# Short: "This Is How Small We Are 🌍" (zoom out from Earth to the Milky Way)

Planned 5 Dec 2026 with the gahanarka-shorts skill. Topic score 24/25 (familiar 5, emotional 4, proven demand 5,
frame 0 5, payoff ladder 5). Demand: "zoom out from Earth" Shorts broke out on small channels (Scienceta 527K views vs
a 2.2K median, ~240x; Unpopular guy 23.6K vs 3K, ~8x). The angle is crowded, so ours differs by: real star positions
(Gaia DR4, released 2 Dec 2026, rendered in Gaia Sky), a "you" framing, and a line that loops.

## Visual plan (picture first)
- Frame 0: Earth filling the frame, India in daylight, north up, already pulling back; first caption visible at 0.
- Progress device: distance counter ("21,000 km" ... "170,000 light-years") from 2.5 s.
- Concrete moment: a chain of 30 Earth-sized circles drawn from Earth to the Moon ("Thirty Earths away").
- Markers that track real positions: "Moon", "Earth", "Our Sun", and "You are here" on the galaxy.
- Climax image (last 15 %): the whole Milky Way, tilted, filling the frame.
- Loop: the last line repeats the first ("...everyone you've ever known." -> "This is everyone you've ever known.").

## Script (63 words, ~31 s; beat start times fixed to the flight)
| Beat | Starts | Line | On screen |
|---|---|---|---|
| B1 | 0.0 s | This is everyone you've ever known. | Earth fills the frame, slow pull-back, slow roll |
| B2 | 2.5 s | Every city. Every ocean. Every person who ever lived. | Earth shrinks; counter appears |
| B3 | 7.0 s | That's the Moon. Thirty Earths away. | Earth low, Moon high; chain of 30 Earths draws between them |
| B4 | 9.8 s | Keep going, and our whole world becomes a dot. | Rise above the planets; Earth becomes a dot ("Earth" ring); the Sun enters |
| B5 | 13.8 s | Then the Sun becomes just another star. | The Sun shrinks to a star ("Our Sun" ring) |
| B6 | 17.8 s | Gaia just mapped nearly two billion of them. | Out through the star field, stars streaming past |
| B7 | 22.0 s | All in one galaxy, with hundreds of billions more. | The Milky Way reveal |
| B8 | 26.8 s | And somewhere in there... is everyone you've ever known. | Hold on the galaxy; "You are here" ring on the Sun's position |

## Fact check
| Claim | Value used | Source |
|---|---|---|
| Earth-Moon distance | 384,400 km average | NASA Moon fact sheet (nssdc.gsfc.nasa.gov/planetary/factsheet/moonfact.html) |
| "Thirty Earths away" | 384,400 / 12,742 km (Earth's diameter) = 30.2 | NASA Earth and Moon fact sheets |
| Gaia "nearly two billion" stars | DR4 (2 Dec 2026): ~2.8 billion sources, positions and motions of nearly two billion stars | ESA DR4 release as reported by newspaceeconomy.ca (2 Dec 2026); ESA Gaia DR4 content page (2.8 billion processed sources); UCL news ("more than two billion stars") |
| Milky Way "hundreds of billions" of stars | 100-400 billion | NASA Goddard (asd.gsfc.nasa.gov/blueshift/?p=7791) |
| "Every person who ever lived" lived on Earth | ~117 billion people ever born (context only) | Population Reference Bureau |
| Distances on the counter | computed from the rendered camera (Gaia Sky camera.json) | flight-small-world.py |
| The Sun about 26,700 light-years from the galactic centre (placement of "You are here") | 8.2 kpc | standard value (e.g. GRAVITY Collaboration 2019) |

Caveat stated nowhere on screen but true: the render shows the brightest 1 million Gaia DR4 stars (Gaia Sky dataset
"Gaia DR4 1M"), not all two billion; the line says Gaia mapped them, not that we show them.

## Credits (description; small on-screen credit from 3 s)
- Visualisation: Gaia Sky (Toni Sagristà, ARI/ZAH, Heidelberg University), MPL 2.0; credit optional, given anyway.
- Star data: ESA/Gaia/DPAC (Gaia DR4).
- Textures in Gaia Sky's high-resolution pack: check each source before publishing (Earth/Moon textures usually NASA).
