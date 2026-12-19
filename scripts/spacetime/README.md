# Spacetime-cloth Shorts (3D, wordless, own code)

Satin "fabric of spacetime" renderer used by two Shorts. No paid APIs, no AI images.

| Folder | Short | Published |
|---|---|---|
| `sun-life/` | 41 "Our Sun's Whole Life on Spacetime ☀️" (52 s) | 17 Dec 2026 (jyhdgOp3SS4) |
| `andromeda/` | 42 "Andromeda vs Our Sun, on Spacetime 🌌" (32 s) | approved 18 Dec 2026 |

Shared: `cloth.c` (cloth heightfield z = −Σ m/√(r²+s²) + ripples; polar mesh, per-pixel analytic normals, point lights, sheen, grid, AO) and `engine.py` (camera, cloth call, ACES tonemap, bloom, depth-tested particle splats).

Build the C library once (here, next to engine.py; git-ignored):

    gcc -O3 -march=native -ffast-math -fPIC -shared cloth.c -o libcloth.so -lm

## sun-life
    cd sun-life
    python3 scene.py still 0 12 24            # stills to /tmp/sl
    python3 scene.py frames 0 1559 frames     # 52 s at 30 fps (split ranges across processes)
    python3 sfx.py MUSIC48.wav 6.35 mix.wav   # "Event Horizon" at 48 kHz; offset 6.35 s

## andromeda
    cd andromeda
    python3 galaxy_sim.py      # ~90 s: two Hernquist halos + 74,000 test stars, positions at every frame -> snaps.npy (~850 MB, git-ignored)
    python3 pick_sun.py        # 'our Sun' = median-outcome star at 8.2 kpc -> sun_idx.npy
    python3 scene.py still 0 10.5 26
    python3 scene.py frames 0 959 frames
    python3 sfx.py MUSIC48.wav mix.wav   # "Majestic-12" at 48 kHz, offset 33.2 s (in the script)

Tools: `orbit_tune.py` (two-body orbit + friction tuning: first pass 3.98 Gyr, merged ~6 Gyr), `peek.py` (top-view check of the simulation), `camtest.py` (compare camera framings on one frame).

Encode: `ffmpeg -framerate 30 -i frames/%05d.jpg -i mix.wav -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p -c:a aac -b:a 320k -shortest out.mp4`
(the mix is limited with `aresample=192000,alimiter=limit=0.79:level=false,aresample=48000` to −14 LUFS, true peak ≈ −2 dB).

Build notes and facts: Project docs `claude/short-suns-whole-life-spacetime.md` and `claude/short-42-andromeda-spacetime-plan.md`.
