#!/bin/bash
# resumable chunked render: worker.sh OUTDIR NF NWORKERS IDX
cd /home/claude/ny/eng
OUT=$1; NF=$2; NW=$3; I=$4
for ((a=I*30; a<NF; a+=NW*30)); do python3 scene.py frames $a $((a+30)) $OUT; done
