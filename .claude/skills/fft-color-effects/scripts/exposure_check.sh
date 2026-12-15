#!/usr/bin/env bash
# exposure_check.sh video [samples=10] — per-sample avg luma and % of clipped-white pixels (>=235, 8-bit SDR)
set -euo pipefail
in="$1"; n="${2:-10}"
dur=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$in")
printf "%8s %8s %10s\n" "time_s" "Y_avg" "white_%"
for k in $(seq 0 $((n-1))); do
  t=$(python3 -c "print(round(($k+0.5)*$dur/$n,2))")
  ffmpeg -v error -ss "$t" -i "$in" -frames:v 1 -vf "scale=270:-2,format=gray" -f rawvideo - | python3 -c "
import sys; b=sys.stdin.buffer.read(); n=len(b) or 1
print('%8s %8.1f %10.2f' % ('$t', sum(b)/n, 100*sum(1 for x in b if x>=235)/n))"
done
echo "เกณฑ์: white_% > 5 ที่หน้าคน = เสี่ยงหน้าขาวล้น (ดูภาพจริงประกอบ)"
