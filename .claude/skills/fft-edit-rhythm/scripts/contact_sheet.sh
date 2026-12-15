#!/usr/bin/env bash
# contact_sheet.sh <video> <out.jpg> [frames=8]  — evenly spaced frames tiled in one row
set -euo pipefail
in="$1"; out="$2"; n="${3:-8}"
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$in")
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
for k in $(seq 0 $((n-1))); do
  t=$(python3 -c "print(($k+0.5)*$dur/$n)")
  ffmpeg -v error -y -ss "$t" -i "$in" -frames:v 1 -vf "scale=-2:360" "$tmp/f_$(printf %02d $k).png"
done
ffmpeg -v error -y -pattern_type glob -i "$tmp/f_*.png" -vf "scale=202:360:force_original_aspect_ratio=decrease,pad=202:360:(ow-iw)/2:(oh-ih)/2,tile=${n}x1" -frames:v 1 "$out"
echo "$out ($n frames, duration ${dur}s)"
