#!/usr/bin/env python3
"""tsv_to_ass.py subs.tsv out.ass [--w 1080 --h 1920 --font Loma --size 64 --marginv 420]
TSV: start<TAB>end<TAB>text (\\N or | = line break). Output: ASS for libass burn-in, white text, thick black outline."""
import sys
a = sys.argv[1:]; src, dst = a[0], a[1]
o = lambda k, d: type(d)(a[a.index(k) + 1]) if k in a else d
W, H, FONT, SIZE, MV = o('--w', 1080), o('--h', 1920), o('--font', 'Loma'), o('--size', 64), o('--marginv', 420)
def ts(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60); return f"{int(h)}:{int(m):02d}:{s:05.2f}"
head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{FONT},{SIZE},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,6,2,2,60,60,{MV},222

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ev = []
for line in open(src, encoding='utf-8-sig'):
    if not line.strip() or line.startswith('#'): continue
    st, en, txt = line.rstrip('\n').split('\t', 2)
    txt = txt.replace('|', r'\N').replace('{', '(').replace('}', ')')
    ev.append(f"Dialogue: 5,{ts(float(st))},{ts(float(en))},Sub,,0,0,0,,{txt}")
open(dst, 'w', encoding='utf-8').write(head + '\n'.join(ev) + '\n')
print(f"{dst}: {len(ev)} ซับ · ฟอนต์ {FONT} {SIZE}px · ห่างขอบล่าง {MV}px")
