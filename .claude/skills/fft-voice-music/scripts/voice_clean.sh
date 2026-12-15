#!/usr/bin/env bash
# voice_clean.sh in(video/audio) out.wav [mild|wind] [target_lufs=-16]
# Clean speech (highpass, denoise, de-ess, gentle compression), then gain to target LUFS + true-peak limiter (-1.5 dBTP). 48k stereo (dual-mono, so LUFS reads correctly in video).
set -euo pipefail
in="$1"; out="$2"; mode="${3:-mild}"; tgt="${4:--16}"
if [ "$mode" = wind ]; then pre="highpass=f=120,equalizer=f=200:t=q:w=1:g=-4,afftdn=nr=18:nf=-35,deesser=i=0.3"
else pre="highpass=f=80,afftdn=nr=10:nf=-40,deesser=i=0.2"; fi
pre="$pre,aformat=channel_layouts=mono,acompressor=threshold=-24dB:ratio=3:attack=5:release=120:makeup=2dB"
I=$(ffmpeg -hide_banner -nostats -i "$in" -map 0:a:0 -af "$pre,ebur128" -f null - 2>&1 | awk '/Integrated loudness/{f=1} f&&/I:/{print $2; exit}')
gain=$(python3 -c "print(round($tgt-($I),2))")
ffmpeg -v error -y -i "$in" -map 0:a:0 -af "$pre,volume=${gain}dB,alimiter=limit=0.84:attack=2:release=50:level=false" -ar 48000 -ac 2 "$out"
echo "ทำความสะอาด ($mode) วัดได้ ${I} LUFS → เพิ่ม ${gain} dB → $out  (ฟังเทียบก่อน/หลังทุกครั้ง)"
