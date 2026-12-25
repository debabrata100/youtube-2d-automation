# LV7 GPU render kit

Renders the LV7 film ("Andromeda vs the Milky Way: where does our Sun go?") on a rented Linux GPU machine instead of the Mac.
Same code as `jobs/lv7` on the Gahanarka SSD (M3 picture lock, 25 Dec 2026).

## What runs where
- **Git (this folder):** code only: the renderer, the simulation (`sim7.c`, `run7.py`), the start script and a tiny web page.
- **Uploaded once per machine:** `lv7-media.zip` (galaxy photo textures, horizon plate, font). These are photo assets, so per the repo's rules they stay out of git. The zip lives on the SSD: `jobs/lv7/lv7-media.zip`.
- **Added on the Mac afterwards:** the music (library tracks, also kept out of git). The machine makes a picture-only film.

## Machine settings (RunPod)
- GPU: RTX 4090 (or any NVIDIA card with 24 GB), a PyTorch/Ubuntu image, container disk 40 GB, expose HTTP port 8000.
- Environment: `NVIDIA_DRIVER_CAPABILITIES=all` (needed for GPU OpenGL), `MODE=bench` or `MODE=film`, optional `NW=3`.
- Start command:
  `bash -c "git clone --depth 1 -b lv7-gpu-render https://github.com/debabrata100/youtube-2d-automation /k && bash /k/render/lv7-gpu/start.sh"`

## Steps the machine takes
1. Installs packages, builds the C parts, checks that OpenGL runs on the GPU. If it can only draw in software, it stops at once.
2. Waits for `lv7-media.zip` to be uploaded on its port 8000 page.
3. Rebuilds the simulation's start data from the same seed as the Mac (checked: identical to 6e-14) and the checkpoints for every shot.
4. `MODE=bench`: times 30 frames of the second pass with one worker and 90 with `NW` workers, plus 60 frames of the crash, and reports seconds per frame. Then it stops itself after 15 minutes.
   `MODE=film`: renders its `RANGE` (default: the whole film) with `NW` workers sharing it one whole shot at a time, so each shot starts from its own checkpoint. It encodes `lv7-4k-picture-<first>-<end>.mp4`, serves it for 6 hours (`KEEP_H`), then stops itself.

## Splitting the film across machines
`python3 film7.py split 3` gives ranges that start at shot boundaries. For the 7:50 cut: `0 4920`, `4920 9690`, `9690 14100`. Start one machine per range with `RANGE="0 4920"` and so on.

Speed test (25 Dec 2026, RTX 3090, 8 vCPU): 2.3–3.4 s per 4K frame with 3 workers. About 3.5–4.5 hours per third of the film.

## Joining the chunks and adding the music on the Mac
Download the chunks into one folder, then run (no re-encoding of the 4K picture; about a minute):
```
bash /Volumes/Gahanarka-SSD/jobs/lv7/lv7_join.sh ~/Downloads
```
