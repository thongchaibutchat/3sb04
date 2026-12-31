#!/usr/bin/env bash
# make_hook_variants.sh body.mp4 hookA.mp4 hookB.mp4 outdir — joins each hook to the same body (re-encode 1080x1920@30)
set -euo pipefail
body="$1"; A="$2"; B="$3"; od="$4"; mkdir -p "$od"
norm="scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,fps=30,format=yuv420p,setsar=1"
hasa(){ ffprobe -v error -select_streams a -show_entries stream=index -of csv=p=0 "$1" | grep -q .; }
for v in A B; do
  h=$([ $v = A ] && echo "$A" || echo "$B")
  if ! hasa "$h"; then  # hook without audio: add silent track so concat works
    ffmpeg -v error -y -i "$h" -f lavfi -i anullsrc=r=48000:cl=stereo -shortest -c:v copy -c:a aac "$od/_hook_$v.mp4"; h="$od/_hook_$v.mp4"; fi
  ffmpeg -v error -y -i "$h" -i "$body" -filter_complex \
   "[0:v]$norm[v0];[1:v]$norm[v1];[0:a]aresample=48000,aformat=channel_layouts=stereo[a0];[1:a]aresample=48000,aformat=channel_layouts=stereo[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]" \
   -map "[v]" -map "[a]" -c:v libx264 -crf 19 -c:a aac -b:a 192k "$od/variant_$v.mp4"
  d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$od/variant_$v.mp4")
  echo "variant_$v.mp4  ${d}s  hook=$(basename "$h")"
done
rm -f "$od"/_hook_*.mp4
echo "เปลี่ยนแค่ฮุก เนื้อหาเหมือนกัน — จดผลใน references/retention_log_template.csv"
