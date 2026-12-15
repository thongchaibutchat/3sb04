#!/usr/bin/env python3
"""vad_spans.py audio_or_video — print speech spans (start end) using Silero VAD from faster-whisper.
Needs: pip install faster-whisper ; ffmpeg on PATH."""
import signal, subprocess, sys, numpy as np
signal.signal(signal.SIGPIPE, signal.SIG_DFL)
from faster_whisper.vad import get_speech_timestamps, VadOptions
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', sys.argv[1], '-map', '0:a:0', '-ac', '1', '-ar', '16000', '-f', 's16le', '-'],
                     capture_output=True, check=True).stdout
a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768
sp = get_speech_timestamps(a, VadOptions(min_silence_duration_ms=400, speech_pad_ms=150))
for s in sp: print(f"{s['start']/16000:.2f}\t{s['end']/16000:.2f}")
print(f"# speech {sum(s['end']-s['start'] for s in sp)/16000:.1f}s of {len(a)/16000:.1f}s", file=sys.stderr)
