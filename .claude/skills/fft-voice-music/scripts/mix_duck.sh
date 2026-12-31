#!/usr/bin/env bash
# mix_duck.sh voice.wav music.(wav|mp3) out.wav [music_db=-18] [target_lufs=-14]
# Music is ducked under the voice (sidechaincompress), then the mix is gained to target LUFS with a -1.5 dBTP limiter.
# Set DUCK_STEM=path.wav to also write the ducked-music stem (for checking the ducking).
set -euo pipefail
v="$1"; m="$2"; out="$3"; mdb="${4:--18}"; tgt="${5:--14}"
vd=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$v")
fo=$(python3 -c "print(max(0,$vd-1.5))")
fc="[1:a]aresample=48000,aformat=channel_layouts=stereo,volume=${mdb}dB,atrim=0:${vd},afade=t=out:st=${fo}:d=1.5[mu];\
[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[vo][sc];\
[mu][sc]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=350:makeup=1[duck];\
[duck]asplit=2[d1][d2];[vo][d1]amix=inputs=2:duration=first:normalize=0[mx]"
tmp=$(mktemp --suffix=.wav); stem=${DUCK_STEM:-$(mktemp --suffix=.wav)}; trap 'rm -f "$tmp"' EXIT
ffmpeg -v error -y -i "$v" -stream_loop -1 -i "$m" -filter_complex "$fc" -map "[mx]" "$tmp" -map "[d2]" "$stem"
I=$(ffmpeg -hide_banner -nostats -i "$tmp" -af ebur128 -f null - 2>&1 | awk '/Integrated loudness/{f=1} f&&/I:/{print $2; exit}')
gain=$(python3 -c "print(round($tgt-($I),2))")
ffmpeg -v error -y -i "$tmp" -af "volume=${gain}dB,alimiter=limit=0.84:attack=2:release=50:level=false" -ar 48000 "$out"
echo "มิกซ์ ${I} LUFS → ${gain} dB → $out"; bash "$(dirname "$0")/measure.sh" "$out" | head -3
