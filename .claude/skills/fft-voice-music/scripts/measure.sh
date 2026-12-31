#!/usr/bin/env bash
# measure.sh file — integrated loudness (LUFS), true peak, loudness range, silences >=1s
set -euo pipefail
in="$1"
if ! ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 "$in" | grep -q .; then echo "ไม่มีสตรีมเสียง"; exit 2; fi
ffmpeg -nostats -hide_banner -i "$in" -map 0:a:0 -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I:|LRA:|Peak:)" | sed 's/^ */  /'
echo "  ช่วงเงียบ (>=1 วิ, < -45 dB):"
ffmpeg -nostats -hide_banner -i "$in" -map 0:a:0 -af silencedetect=n=-45dB:d=1 -f null - 2>&1 | grep -oE "silence_(start|end): [0-9.]+" | paste - - | sed 's/^/    /' || true
