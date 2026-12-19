# Earth-lighting engine (scripts/earth)

A real globe for Shorts: NASA Blue Marble by day, NASA city lights at night, lit by the real Sun for any UTC moment,
with atmosphere, stars, time-zone glow and a gold "midnight front". First used for Short 43 "Which Country Gets 2027 First?".

- `prep.py`: downloads the data (GitHub only) and builds `data/zoneidx.npy`, `zones.json`, `citypts.json`, `islands.json`.
  Copy `assets/nasa/lv3/world.topo.bathy.200412.3x5400x2700.jpg` to `day.jpg` first.
- `globe.c` (build: `gcc -O3 -march=native -ffast-math -fPIC -shared -o libglobe.so globe.c -lm`) + `earth.py`: the renderer.
- `scene.py`: Short 43 (shots, captions, fireworks, date line, calendar). `python3 scene.py stills 0,5,10 out.jpg`,
  `python3 scene.py frames A B DIR`; `worker.sh DIR NF NWORKERS IDX` renders resumable 30-frame chunks.
- `retime.py JOB_DIR`: reads the paid narration (ElevenLabs alignment) and writes `timing.json` + `voice.wav`; the whole film re-times.
- `sfx.py OUT.wav [voice.wav]`: music (Between The Spaces) + synthesised fireworks/ticks/whooshes, ducked under the voice.

Credits: NASA Earth Observatory (Blue Marble, city lights); time zones: timezone-boundary-builder, © OpenStreetMap contributors (ODbL);
Natural Earth (coastlines, date line). Generated data, frames and media are git-ignored.
