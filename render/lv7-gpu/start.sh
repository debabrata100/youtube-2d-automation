#!/bin/bash
# LV7 GPU render kit: runs inside a rented Linux GPU machine (RunPod or similar), started by the machine's start command:
#   bash -c "git clone --depth 1 -b lv7-gpu-render https://github.com/debabrata100/youtube-2d-automation /k && bash /k/render/lv7-gpu/start.sh"
# Environment:
#   MODE=bench  (default) a short speed test, then the machine stops itself
#   MODE=film   the whole 7:50 film in 4K, picture only (lv7-final-4k-picture.mp4), kept for download, then it stops itself
#   NW=3        render workers sharing the frames
#   KEEP_H=6    hours to keep serving the finished film before stopping (film mode)
# A small web page on port 8000 shows progress, takes the one upload it needs (lv7-media.zip: textures, plate, font),
# and serves the results for download. No credentials, music or photos are in git.
set -u
K="$(cd "$(dirname "$0")" && pwd)"; WD=${WD:-/workspace/lv7}; MODE=${MODE:-bench}; NW=${NW:-3}; KEEP_H=${KEEP_H:-6}
mkdir -p "$WD/out" "$WD/sim" "$WD/logs" && cp -r "$K"/* "$WD"/ && cd "$WD" || exit 1
MEDIA=/workspace/lv7-media.zip
(nohup python3 "$WD/serve.py" "$WD/out" "$MEDIA" > "$WD/logs/serve.log" 2>&1 &)
log() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*" | tee -a "$WD/out/status.txt"; }
stop_machine() {      # stop this machine so it stops costing money (RunPod pods carry their own id and a pod-scoped key)
  log "stopping the machine"; sync
  if command -v runpodctl > /dev/null && [ -n "${RUNPOD_POD_ID:-}" ]; then runpodctl stop pod "$RUNPOD_POD_ID"; fi
  [ -n "${NOSTOP:-}" ] || sleep 600; exit 0
}
log "mode=$MODE workers=$NW cpus=$(nproc) ram=$(free -g | awk '/Mem/ {print $2}')GB gpu=$(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null)"

# ---------------------------------------------------------------- setup (about 3-6 minutes)
if [ -z "${SKIP_SETUP:-}" ]; then
  log "installing packages"
  export DEBIAN_FRONTEND=noninteractive
  (apt-get update -qq && apt-get install -y -qq build-essential ffmpeg libegl1 libgl1 libgles2 libglvnd0) > logs/apt.log 2>&1
  pip install -q numpy scipy opencv-python-headless pillow moderngl glcontext > logs/pip.log 2>&1
fi
gcc -O3 -fopenmp -shared -fPIC -o libsim7.so sim7.c -lm && gcc -O3 -fopenmp -shared -fPIC -o libgview.so gview.c -lm || { log "BUILD FAILED"; stop_machine; }
GLR=$(python3 -c "import moderngl; c = moderngl.create_standalone_context(require=410, backend='egl'); print(c.info['GL_RENDERER'])" 2>&1 | tail -1)
log "OpenGL renderer: $GLR"
[ -n "${ALLOW_SOFT:-}" ] || case "$GLR" in *llvmpipe*|*rror*) log "NO GPU OPENGL: this machine can only draw in software (needs NVIDIA_DRIVER_CAPABILITIES=all). Stopping."; stop_machine;; esac

KT=${KTAG:-f1}; KS=${KSCALE:-32}
# the media (galaxy photo textures, horizon plate, font) are not in git: they are uploaded on the web page, port 8000
if [ ! -f "$MEDIA" ]; then log "WAITING for lv7-media.zip: open this machine's port 8000 page and upload it"; fi
for i in $(seq 1 480); do [ -f "$MEDIA" ] && break; sleep 15; done
[ -f "$MEDIA" ] || { log "no media uploaded in 2 hours"; stop_machine; }
python3 -c "import zipfile; zipfile.ZipFile('$MEDIA').extractall('$WD')" || { log "MEDIA ZIP BROKEN"; stop_machine; }
log "media unpacked: $(ls "$WD/tex" "$WD/plate" | tr '\n' ' ')"
export TAG=$KT SCALE=$KS W=${RW:-3840} FPS=30 RENDERER=gl HF=.6 MESH=1 MGRID=1024 PTAU=.5 FONT="$WD/Teko.ttf" OUT="$WD/frames" OMP_NUM_THREADS=1
mkdir -p "$OUT"
log "simulation start data (same seed as the Mac)"
ICONLY=1 OUTDIR=sim python3 run7.py $KS 42 $KT >> logs/ic.log 2>&1 || { log "IC FAILED"; tail -5 logs/ic.log >> out/status.txt; stop_machine; }
log "simulation checkpoints for every shot"
NPROC=$(OMP_NUM_THREADS= nproc) OMP_NUM_THREADS=1 python3 film7.py ckpt > logs/ck.log 2>&1 || { log "CHECKPOINTS FAILED"; tail -5 logs/ck.log >> out/status.txt; stop_machine; }
log "$(tail -1 logs/ck.log | sed 's/checkpoints \[.*\]/checkpoints done:/')"

# workers share a frame range: each claims one frame at a time (lock files), so none sits idle
render_shared() {     # $1 first frame, $2 end frame (exclusive), $3 workers, $4 log name
  local a=$1 b=$2 n=$3 pids=()
  for k in $(seq 1 "$n"); do python3 film7.py render "$a" "$b" >> "logs/$4_$k.log" 2>&1 & pids+=($!); done
  wait "${pids[@]}"
}
count() { ls "$OUT" | grep -c '^f.*jpg$'; }

if [ "$MODE" = bench ]; then
  # the heavy second pass (frames 7650-) and the cold open's crash (frames 180-): first one worker, then NW workers
  for spec in "7650 1 30" "7680 $NW 90" "180 $NW 60"; do
    set -- $spec; a=$1; n=$2; c=$3; b=$((a + c)); rm -f logs/bench_*.log
    t0=$(date +%s.%N); render_shared "$a" "$b" "$n" bench; t1=$(date +%s.%N)
    # steady speed from each frame's own time, leaving out each worker's first frame (start-up and simulation catch-up)
    res=$(python3 -c "
import glob, statistics as st
ts = []
for f in glob.glob('logs/bench_*.log'):
    v = [float(l.split()[-1][:-1]) for l in open(f) if l.startswith('f')]; ts += v[1:]
m = st.mean(ts) if ts else float('nan')
print(f'{m:.2f} s per frame per worker, {m / $n:.2f} s per frame with $n worker(s); wall clock incl. start-up {($t1 - $t0) / $c:.2f} s')")
    log "BENCH frames $a-$((b - 1)): $res"
  done
  python3 -c "
import glob, cv2, numpy as np
ims = [cv2.resize(cv2.imread(f), (960, 540)) for f in sorted(glob.glob('$OUT/f*.jpg'))[::30][:4]]
cv2.imwrite('$WD/out/bench_sheet.jpg', np.vstack([np.hstack(ims[i:i + 2]) for i in range(0, len(ims) - 1, 2)]))" 2>/dev/null
  cp "$OUT/f07660.jpg" "$WD/out/" 2>/dev/null
  log "BENCH DONE"; [ -n "${NOSTOP:-}" ] || sleep 900; stop_machine
fi

# ---------------------------------------------------------------- the whole film
N=$(python3 film7.py plan | awk '/^frames/ {print $2}'); log "film: $N frames, $NW workers"
render_shared 0 "$N" "$NW" film &
RP=$!
while kill -0 $RP 2> /dev/null; do sleep 60; log "frames $(count) / $N"; done
[ "$(count)" -ge "$N" ] || { log "RENDER INCOMPLETE: $(count) / $N"; stop_machine; }
log "encoding the 4K film"
# picture only: the music (library tracks, never on a rented machine or in git) is added on the Mac afterwards
ffmpeg -v error -y -framerate 30 -i "$OUT/f%05d.jpg" -c:v libx264 -preset medium -crf 16 -pix_fmt yuv420p -movflags +faststart "$WD/out/lv7-final-4k-picture.mp4" 2> logs/enc.log || { log "ENCODE FAILED"; stop_machine; }
log "FILM DONE: lv7-final-4k-picture.mp4 ($(du -h "$WD/out/lv7-final-4k-picture.mp4" | cut -f1)) is ready to download for ${KEEP_H} hours"
sleep $((KEEP_H * 3600)); stop_machine
