#!/usr/bin/env bash
# hdr_to_sdr.sh in.mp4 out.mp4 [natural|contrast] — HLG/PQ HDR -> SDR bt709 yuv420p (audio copied)
set -euo pipefail
in="$1"; out="$2"; mode="${3:-natural}"
trc=$(ffprobe -v error -select_streams v:0 -show_entries stream=color_transfer -of default=nw=1:nk=1 "$in" | head -1 | tr -d "[:space:],")
case "$trc" in
  arib-std-b67) tin=arib-std-b67 ;;
  smpte2084)    tin=smpte2084 ;;
  *) echo "ไม่ใช่ HDR ($trc) — คัดลอกโดยไม่แปลงสี"; ffmpeg -v error -y -i "$in" -c copy "$out"; exit 0 ;;
esac
if [ "$mode" = contrast ]; then tm="tonemap=hable:desat=0"; npl=100; else tm="tonemap=mobius:param=0.3:desat=0"; npl=150; fi
vf="zscale=t=linear:npl=${npl}:tin=${tin}:pin=bt2020:min=bt2020nc,format=gbrpf32le,zscale=p=bt709,tonemap=${tm},zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
ffmpeg -v error -y -i "$in" -vf "$vf" -c:v libx264 -crf 18 -preset medium \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -c:a copy "$out"
echo "แปลง $trc -> bt709 ($mode) : $out"
