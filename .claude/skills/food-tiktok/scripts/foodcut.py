#!/usr/bin/env python3
"""foodcut.py — TikTok food clip builder (9:16, 1080x1920, 30fps).

Usage:  python3 foodcut.py project.json            # full build
        python3 foodcut.py project.json --only 3,4 # re-render some segments, then rebuild
        python3 foodcut.py project.json --plan     # print timeline only

Project JSON: see ../references/example_project.json and SKILL.md.
Everything audio is self-synthesised (music + meme SFX) unless "music" points to a rights-cleared file.
"""
import os, sys, json, math, shutil, subprocess, argparse
import numpy as np

W, H, FPS, SR = 1080, 1920, 30, 48000
HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.abspath(os.path.join(HERE, '..', 'assets', 'fonts'))
TONEMAP = ("zscale=t=linear:npl=150:tin=arib-std-b67:pin=bt2020:min=bt2020nc,format=gbrpf32le,"
           "zscale=p=bt709,tonemap=tonemap=mobius:param=0.3:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
TONEMAP_PQ = TONEMAP.replace('tin=arib-std-b67', 'tin=smpte2084')
GRADES = {
    'food':  "eq=saturation=1.22:contrast=1.07:brightness=0.01,colorbalance=rs=0.03:gs=0.01:bs=-0.04:rm=0.03:bm=-0.03,unsharp=5:5:0.55",
    'warm':  "eq=saturation=1.12:contrast=1.04,colorbalance=rs=0.05:bs=-0.05:rm=0.03:bm=-0.03",
    'clean': "eq=saturation=1.05:contrast=1.03",
    'bw':    "eq=saturation=0:contrast=1.15",
    'none':  "null",
}

def run(cmd, **kw):
    return subprocess.run(cmd, check=True, **kw)

def probe(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                        'stream=width,height,r_frame_rate,color_transfer:stream_side_data=rotation:format=duration',
                        '-of', 'json', path], capture_output=True, text=True)
    j = json.loads(r.stdout or '{}'); s = (j.get('streams') or [{}])[0]
    num, den = (s.get('r_frame_rate') or '30/1').split('/'); fps = float(num) / max(float(den), 1)
    rot = 0
    for sd in s.get('side_data_list', []) or []:
        if 'rotation' in sd: rot = int(sd['rotation'])
    w, h = s.get('width', W), s.get('height', H)
    if abs(rot) in (90, 270): w, h = h, w
    has_a = bool(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index', '-of', 'csv=p=0', path],
                                capture_output=True, text=True).stdout.strip())
    return dict(w=w, h=h, fps=fps, trc=s.get('color_transfer', ''), dur=float(j.get('format', {}).get('duration', 0)), audio=has_a)

def ease(u): u = min(max(u, 0), 1); return u * u * (3 - 2 * u)

# ------------------------------------------------------------------ timeline
def load(pj):
    P = json.load(open(pj)); base = os.path.dirname(os.path.abspath(pj))
    P['_base'] = base; P.setdefault('bpm', 118); P.setdefault('grade', 'food'); P.setdefault('music', 'auto')
    beat = 60.0 / P['bpm']; t = 0
    for i, s in enumerate(P['segments']):
        s['_i'] = i
        if 'beats' in s: s['dur'] = s['beats'] * beat
        s.setdefault('fx', 'normal'); s.setdefault('speed', 0.4 if s['fx'] in ('slow', 'ramp') else 1.0)
        s.setdefault('zoom', 'none'); s.setdefault('audio', P.get('audio', 'nat')); s.setdefault('music', 'groove')
        frz = s.get('freeze', 0) if s['fx'] == 'freeze' else 0
        if s['fx'] == 'freeze' and not frz: s['freeze'] = frz = 1.0
        n = int(round((s['dur'] + frz) * FPS)); s['_t0'] = t / FPS; s['_n'] = n; s['_t1'] = (t + n) / FPS; t += n
        if s.get('src') and not s['src'].startswith('#'):
            s['_path'] = s['src'] if os.path.isabs(s['src']) else os.path.join(base, s['src'])
    P['_T'] = t / FPS
    ab = lambda p: p if os.path.isabs(p) else os.path.join(base, p)
    P['_amap'] = {ab(k): ab(v) for k, v in P.get('audio_map', {}).items()}
    for v in P.get('voice', []):                     # placed voice lines (voice-over / re-synced dialogue)
        v['_path'] = ab(v['src']); sg = P['segments'][v['seg']] if 'seg' in v else None
        v['_at'] = (sg['_t0'] if sg else 0) + v.get('off', v.get('at', 0) if not sg else 0)   # video -> cleaned voice stem (same timing)
    return P

def plan(P):
    rows = []
    for s in P['segments']:
        txt = ' / '.join(x.get('t', '') for x in s.get('text', []))
        rows.append(f"{s['_i']:>2}  {s['_t0']:6.2f}–{s['_t1']:6.2f}  {s['fx']:<6} x{s['speed']:<4} {os.path.basename(s.get('src',''))[:22]:<22} {s['music']:<6} {txt}")
    return "\n".join(rows) + f"\nTOTAL {P['_T']:.2f}s"

# ------------------------------------------------------------------ video
def frame_filter(info, s, P, cw=1620, ch=2880):
    tm = ''
    if 'arib-std-b67' in info['trc']: tm = TONEMAP + ','
    elif 'smpte2084' in info['trc']: tm = TONEMAP_PQ + ','
    cx, cy = s.get('cx', 0.5), s.get('cy', 0.5)
    land = info['w'] > info['h'] * 1.05
    if land and s.get('layout', 'fill') == 'blur':      # landscape on blurred bg
        f = (f"{tm}scale={cw}:-2,setsar=1,split[a][b];[a]scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch},"
             f"gblur=sigma=40,eq=brightness=-0.1[bg];[bg][b]overlay=0:(H-h)/2")
    else:
        f = (f"{tm}scale={cw}:{ch}:force_original_aspect_ratio=increase,setsar=1,"
             f"crop={cw}:{ch}:'(iw-{cw})*{cx}':'(ih-{ch})*{cy}'")
    return f

def zoom_expr(kind, n):
    N = max(n - 1, 1)
    if kind == 'in':    z = f"1+0.10*on/{N}"
    elif kind == 'out': z = f"1.10-0.10*on/{N}"
    elif kind == 'punch': z = "if(lt(on,7),1.22-0.22*on/7,1+0.03*(on-7)/%d)" % N
    elif kind == 'crash': z = f"1+0.35*pow(on/{N},2)"          # fast push into the food
    else: z = "1"
    return f"zoompan=z='{z}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s={W}x{H}:fps={FPS}"

def render_part(s, P, path, tin, span, speed, n_out, out, zoom, interp):
    info = probe(path)
    native = speed < 1 and info['fps'] * speed >= FPS - 1        # e.g. 60fps source at 0.5x: real frames, no interpolation
    small = speed < 1 and not native and interp in ('mci', 'blend')   # interpolate at 1080x1920, then upscale
    f = frame_filter(info, s, P, *((W, H) if small else (1620, 2880)))
    if speed != 1.0:
        if native:                                # real high-fps footage: just retime
            f += f",setpts=PTS/{speed}"
        elif speed < 1 and interp == 'mci':
            f += f",fps={info['fps']:.3f},minterpolate=fps={min(120, FPS / speed):.3f}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,setpts=PTS/{speed},scale=1620:2880:flags=bicubic"
        elif speed < 1 and interp == 'blend':
            f += f",minterpolate=fps={min(120, FPS / speed):.3f}:mi_mode=blend,setpts=PTS/{speed},scale=1620:2880:flags=bicubic"
        else:
            f += f",setpts=PTS/{speed}"
    f += f",fps={FPS},{zoom_expr(zoom, n_out)},{GRADES[s.get('grade', P['grade'])]}"
    if s['fx'] == 'freeze' and out.endswith('_b.mp4') is False and s.get('freeze'):
        f += f",tpad=stop_mode=clone:stop_duration={s['freeze']}"
    f += ",format=yuv420p"
    run(['ffmpeg', '-y', '-v', 'error', '-ss', f'{tin:.3f}', '-t', f'{span + 0.5:.3f}', '-i', path,
         '-filter_complex', f'[0:v]{f}[v]', '-map', '[v]', '-frames:v', str(n_out), '-c:v', 'libx264', '-preset', 'fast',
         '-crf', '16', '-pix_fmt', 'yuv420p', '-r', str(FPS), out])

def card(s, out):
    """solid/gradient card segment (src '#RRGGBB')"""
    col = s['src'][1:]; n = s['_n']
    run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', f'color=c=0x{col}:s={W}x{H}:r={FPS}:d={n / FPS + 0.1}',
         '-vf', 'vignette=PI/4,noise=c0s=6:c0f=t', '-frames:v', str(n), '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out])

def render_seg(s, P, SEG):
    out = os.path.join(SEG, f"s{s['_i']:02d}.mp4")
    if s['src'].startswith('#'): card(s, out); return out
    interp = s.get('interp', P.get('interp', 'mci'))
    if s['fx'] == 'ramp':                           # normal speed -> slow-mo at ramp_at
        ra = s.get('ramp_at', 0.4); nA = int(round(s['_n'] * ra)); nB = s['_n'] - nA
        a, b = out.replace('.mp4', '_a.mp4'), out.replace('.mp4', '_b.mp4')
        render_part(s, P, s['_path'], s['in'], nA / FPS, 1.0, nA, a, s['zoom'] if s['zoom'] != 'crash' else 'none', interp)
        render_part(s, P, s['_path'], s['in'] + nA / FPS, nB / FPS * s['speed'], s['speed'], nB, b,
                    'crash' if s['zoom'] in ('crash', 'punch') else 'in', interp)
        lst = out + '.txt'; open(lst, 'w').write(f"file '{a}'\nfile '{b}'\n")
        run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', out])
        return out
    span = s['dur'] * s['speed']
    n_clip = int(round(s['dur'] * FPS)) if s['fx'] != 'freeze' else s['_n']
    render_part(s, P, s['_path'], s['in'], span, s['speed'], s['_n'], out, s['zoom'], interp)
    return out

# ------------------------------------------------------------------ motion fx pass (shake, flash, meme freeze look)
def fx_pass(P, src, dst):
    import cv2
    T = P['_T']; N = int(round(T * FPS)); rng = np.random.default_rng(7)
    shakes, flashes, memes, punches = [], [], [], []
    for s in P['segments']:
        t0 = s['_t0']
        if s.get('shake'): shakes.append(t0 + (s['dur'] if s['fx'] == 'freeze' else 0))
        if s.get('flash'): flashes.append(t0)
        if s['fx'] == 'freeze': memes.append((t0 + s['dur'], s['_t1'])); shakes.append(t0 + s['dur'])
        if s.get('cut') == 'smash' and s['_i']: punches.append(t0)
    sys.path.insert(0, HERE); import textfx
    from PIL import Image
    stick = []                                           # (f0, f1, rgba ndarray-ready PIL, x, y)
    for s in P['segments']:
        for L in s.get('stickers', []):
            im = textfx.make(L); a = s['_t0'] + L.get('at', 0)
            b = a + L['dur'] if 'dur' in L else s['_t1']
            stick.append((int(round(a * FPS)), int(round(b * FPS)), im, L.get('x', 540), L.get('y', 400), L.get('anim', 'pop')))
    dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'fast', '-crf', '15', '-pix_fmt', 'yuv420p', dst], stdin=subprocess.PIPE)
    for f in range(N):
        buf = dec.stdout.read(W * H * 3)
        if len(buf) < W * H * 3: break
        img = np.frombuffer(buf, np.uint8).reshape(H, W, 3).copy(); t = f / FPS
        for a, b in memes:                               # meme freeze: hard contrast + vignette + slow push
            if a <= t < b:
                u = (t - a) / max(b - a, 1e-3); z = 1.0 + 0.12 * ease(u)
                M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, z); img = cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REFLECT)
                g = img.astype(np.float32); g = (g - 128) * 1.18 + 128
                yy, xx = np.ogrid[:H, :W]; v = 1 - 0.55 * (((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.75)) ** 2)
                img = np.clip(g * v[..., None], 0, 255).astype(np.uint8)
        for a in punches:
            k = f - int(round(a * FPS))
            if 0 <= k < 5:
                s_ = 1 + 0.09 * (1 - k / 5) ** 2; M = cv2.getRotationMatrix2D((W / 2, H / 2), 0, s_)
                img = cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REFLECT)
                if k < 2: img = cv2.blur(img, (1, 25 if k == 0 else 11))
        for a in shakes:
            k = f - int(round(a * FPS))
            if 0 <= k < 10:
                amp = 18 * (1 - k / 10); dx, dy = rng.uniform(-amp, amp, 2); rot = rng.uniform(-1, 1) * (1 - k / 10)
                M = cv2.getRotationMatrix2D((W / 2, H / 2), rot, 1.04); M[:, 2] += (dx, dy)
                img = cv2.warpAffine(img, M, (W, H), borderMode=cv2.BORDER_REFLECT)
        for a in flashes:
            k = t - a
            if 0 <= k < 0.25: img = np.clip(img.astype(np.float32) + 255 * (1 - k / 0.25) ** 2 * 0.8, 0, 255).astype(np.uint8)
        live = [x for x in stick if x[0] <= f < x[1]]
        if live:
            pil = Image.fromarray(img).convert('RGBA')
            for f0, f1, im, x, y, anim in live:
                k = f - f0; left = f1 - f
                sc = 1.0
                if anim == 'pop': sc = [0.3, 0.75, 1.12, 1.06, 1.0][k] if k < 5 else 1.0 + 0.015 * math.sin(k / 4)
                al = min(1, left / 4) if left < 4 else 1.0
                st = im if sc == 1.0 else im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BILINEAR)
                if al < 1: st = st.copy(); st.putalpha(st.getchannel('A').point(lambda v: int(v * al)))
                xx, yy = int(x - st.width / 2), int(y - st.height / 2)
                if anim == 'slide' and k < 6: xx -= int((1 - k / 6) ** 2 * 900)
                pil.alpha_composite(st, (max(0, xx), max(0, yy)), (max(0, -xx), max(0, -yy)))
            img = np.asarray(pil.convert('RGB'))
        enc.stdin.write(np.ascontiguousarray(img).tobytes())
    enc.stdin.close(); enc.wait(); dec.wait()

# ------------------------------------------------------------------ text (ASS, Kanit, everything >= 70px)
# NOTE: Kanit has tall line metrics: libass size ~1.65x the visible em (measured: 104 -> ~63px). say 132 ~= 80px visible.
ASS_HEAD = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: hook,Kanit Black,190,&H00FFFFFF,&H0000E1FF,&H00000000,&H64000000,0,0,0,0,100,100,0,0,1,10,5,5,50,50,0,222
Style: say,Kanit ExtraBold,132,&H00FFFFFF,&H0000E1FF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,9,4,2,60,60,470,222
Style: label,Kanit Black,125,&H00101010,&H00FFFFFF,&H0000D7FF,&H00000000,0,0,0,0,100,100,0,0,3,18,0,5,40,40,0,222
Style: meme,Kanit Black,210,&H0000E6FF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,12,6,5,40,40,0,222
Style: step,Kanit Black,125,&H00FFFFFF,&H00FFFFFF,&H003C3CE6,&H00000000,0,0,0,0,100,100,2,0,3,16,0,7,60,60,0,222
Style: score,Kanit Black,300,&H0000E1FF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,14,7,5,40,40,0,222
Style: small,Kanit Bold,125,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,6,2,5,60,60,0,222

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

def ts(t):
    t = max(t, 0); return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"

_FONT = {}
def text_w(txt, ass_size, face='Kanit-ExtraBold.ttf'):
    """approx. rendered width in px of plain text for an ASS size (Kanit factor 1.65)"""
    from PIL import ImageFont
    k = (face, ass_size)
    if k not in _FONT: _FONT[k] = ImageFont.truetype(os.path.join(FONTS, face), max(8, int(ass_size / 1.65)))
    return _FONT[k].getlength(txt.replace('*', ''))

def wrap_chunks(chunks, size, maxw=900):
    """join '|' chunks into lines no wider than maxw (Thai has no spaces, so libass cannot wrap it)"""
    lines = ['']
    for c in chunks:
        if lines[-1] and text_w(lines[-1] + c, size) > maxw: lines.append(c)
        else: lines[-1] += c
    return lines

def hi(txt):
    """*word* -> yellow highlight"""
    out, on = '', False
    for part in txt.split('*'):
        out += part if not on else r"{\c&H00E1FF&}" + part + r"{\c&HFFFFFF&}"
        on = not on
    return out.replace('\n', r'\N')

def build_ass(P, path):
    ev = []; rng = np.random.default_rng(2)
    def add(a, b, st, txt, layer=5): ev.append(f"Dialogue: {layer},{ts(a)},{ts(b)},{st},,0,0,0,,{txt}")
    items = []
    for s in P['segments']:
        for x in s.get('text', []):
            a = s['_t0'] + x.get('at', 0); b = s['_t0'] + x['dur'] + x.get('at', 0) if 'dur' in x else s['_t1']
            items.append((a, b, x))
    for x in P.get('captions', []): items.append((x['start'], x['end'], x))
    for v in P.get('voice', []):                   # subtitles that ride with each voice line
        for c in v.get('cap', []):
            a0, b0, txt = c[0], c[1], c[2]; st = c[3] if len(c) > 3 else 'say'
            items.append((v['_at'] + a0, v['_at'] + b0, {'style': st, 't': txt}))
    for a, b, x in items:
        st = x.get('style', 'say'); t = x.get('t', '')
        pos = x.get('pos')
        if st == 'hook':
            p = pos or (540, 560)
            add(a, b, st, r"{\fad(60,120)\pos(%d,%d)\fscx40\fscy40\t(0,140,\fscx112\fscy112)\t(140,260,\fscx100\fscy100)}" % tuple(p) + hi(t))
        elif st == 'say':                                 # chunked pop: "วันนี้|จะทำ|*ไข่เจียว*"
            chunks = t.split('|'); n = len(chunks); d = (b - a) / n
            for k in range(n):
                shown = '\n'.join(wrap_chunks(chunks[:k + 1], 132))
                add(a + k * d, a + (k + 1) * d if k < n - 1 else b, st,
                    (r"{\fscx92\fscy92\t(0,90,\fscx100\fscy100)}" if True else '') + hi(shown))
        elif st == 'label':
            p = pos or (540, 1180); ang = x.get('angle', -4)
            add(a, b, st, r"{\fad(40,120)\pos(%d,%d)\frz%d\fscx30\fscy30\t(0,120,\fscx108\fscy108)\t(120,200,\fscx100\fscy100)}" % (p[0], p[1], ang) + hi(t))
        elif st == 'meme':
            p = pos or (540, 820); ang = x.get('angle', int(rng.integers(-7, 8)))
            add(a, b, st, r"{\fad(30,100)\pos(%d,%d)\frz%d\fscx20\fscy20\t(0,110,\fscx125\fscy125)\t(110,220,\fscx100\fscy100)}" % (p[0], p[1], ang) + hi(t))
        elif st == 'step':
            add(a, b, st, r"{\fad(80,120)\move(-300,300,60,300,0,180)}" + hi(t))
        elif st == 'score':
            p = pos or (540, 900)
            add(a, b, st, r"{\fad(60,200)\pos(%d,%d)\fscx10\fscy10\t(0,200,\fscx120\fscy120)\t(200,320,\fscx100\fscy100)}" % tuple(p) + hi(t))
        else:
            p = pos or (540, 1500)
            add(a, b, 'small', r"{\fad(100,150)\pos(%d,%d)}" % tuple(p) + hi(t))
    open(path, 'w').write(ASS_HEAD + "\n".join(ev) + "\n")

# ------------------------------------------------------------------ audio: original synth music + meme SFX
def _env(n, a=0.005, r=0.2):
    t = np.arange(n) / SR; return np.minimum(1, t / a) * np.exp(-t / r)

def _lp(x, cutoff):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(2, cutoff, 'low', fs=SR, output='sos'), x)

def _bp(x, lo, hi):
    from scipy.signal import butter, sosfilt
    return sosfilt(butter(2, [lo, hi], 'band', fs=SR, output='sos'), x)

def hz(m): return 440 * 2 ** ((m - 69) / 12)

class Synth:
    def __init__(s, seed=1): s.rng = np.random.default_rng(seed)
    def kick(s):
        t = np.arange(int(0.32 * SR)) / SR
        return np.sin(2 * np.pi * (48 + 120 * np.exp(-t * 30)) * t) * np.exp(-t * 10)
    def snare(s):
        t = np.arange(int(0.22 * SR)) / SR
        return (_bp(s.rng.standard_normal(len(t)), 1500, 9000) * 0.8 + 0.4 * np.sin(2 * np.pi * 185 * t)) * np.exp(-t * 18) * 0.7
    def clap(s):
        n = int(0.2 * SR); x = _bp(s.rng.standard_normal(n), 900, 5000); e = np.zeros(n)
        for k in range(3): i = int(k * 0.011 * SR); e[i:] += np.exp(-np.arange(n - i) / SR * (60 if k < 2 else 14))
        return x * e * 0.35
    def hat(s, open_=False):
        n = int((0.18 if open_ else 0.05) * SR); t = np.arange(n) / SR
        return _bp(s.rng.standard_normal(n), 6000, 14000) * np.exp(-t * (14 if open_ else 70)) * 0.28
    def bass(s, m, dur):
        n = int(dur * SR); t = np.arange(n) / SR; f = hz(m)
        saw = 2 * ((t * f) % 1) - 1; x = _lp(saw, 700) * 0.8 + np.sin(2 * np.pi * f * t) * 0.6
        return x * np.minimum(1, t / 0.004) * np.exp(-t / (dur * 0.9 + 0.05))
    def epiano(s, m, dur, vel=1.0):
        n = int(dur * SR); t = np.arange(n) / SR; f = hz(m)
        x = np.sin(2 * np.pi * f * t + 0.8 * np.exp(-t * 6) * np.sin(2 * np.pi * f * 2 * t)) + 0.25 * np.sin(2 * np.pi * f * 3 * t) * np.exp(-t * 5)
        return x * _env(n, 0.003, dur * 0.5 + 0.08) * 0.22 * vel
    def pluck(s, m, dur):
        n = int(dur * SR); t = np.arange(n) / SR; f = hz(m)
        return (np.sign(np.sin(2 * np.pi * f * t)) * 0.4 + np.sin(2 * np.pi * f * t)) * np.exp(-t * 9) * 0.12
    def pad(s, ms, dur):
        n = int(dur * SR); t = np.arange(n) / SR; x = np.zeros(n)
        for m in ms:
            for d in (-0.1, 0.1): x += np.sin(2 * np.pi * hz(m) * (1 + d / 100) * t)
        return _lp(x, 1800) * np.minimum(1, t / 0.4) * np.minimum(1, (dur - t) / 0.4).clip(0) * 0.05

def mix_into(buf, x, t, g=1.0):
    i = int(t * SR)
    if i >= len(buf) or i + len(x) <= 0: return
    j = min(len(buf), i + len(x)); k0 = max(0, -i); buf[max(i, 0):j] += x[k0:j - i] * g

PROG = [(53, [65, 69, 72, 76]), (50, [62, 65, 69, 72]), (46, [62, 65, 70, 74]), (48, [64, 67, 70, 72])]  # F  Dm  Bb  C7

def build_music(P):
    T = P['_T']; n = int((T + 1) * SR); M = np.zeros(n); D = np.zeros(n); sy = Synth(3)
    beat = 60 / P['bpm']; step = beat / 4
    def mode_at(t):
        for s in P['segments']:
            if s['_t0'] <= t < s['_t1']: return s['music']
        return 'stop'
    k = 0
    while k * step < T:
        t = k * step; mode = mode_at(t); i16 = k % 16; bar = k // 16; root, ch = PROG[bar % 4]
        sw = step * 0.12 if i16 % 2 else 0                      # light swing
        if mode in ('groove', 'drop', 'hype'):
            if i16 in (0, 6, 8) or (mode == 'hype' and i16 % 4 == 0): mix_into(D, sy.kick(), t, 1.0)
            if i16 in (4, 12): mix_into(D, sy.snare(), t, 0.8); mix_into(D, sy.clap(), t, 0.8)
            mix_into(D, sy.hat(i16 in (2, 10)), t + sw, 0.9 if i16 % 2 else 0.6)
            if i16 in (0, 3, 6, 8, 11, 14): mix_into(M, sy.bass(root - 12 + (7 if i16 == 11 else 0), step * 1.6), t, 0.55)
            if i16 in (2, 6, 10, 14): [mix_into(M, sy.epiano(m, step * 1.3, 0.9), t + sw + 0.004 * j) for j, m in enumerate(ch)]
            if i16 in (0, 7, 13) and mode == 'hype': mix_into(M, sy.pluck(ch[(bar + i16) % 4] + 12, step * 2), t, 1.0)
        elif mode in ('half', 'slow'):                            # breakdown for slow-mo
            if i16 == 0:
                [mix_into(M, sy.epiano(m, beat * 3.5, 0.7), t + 0.03 * j) for j, m in enumerate(ch)]
                mix_into(M, sy.pad(ch[:3], beat * 4), t); mix_into(M, sy.bass(root - 12, beat * 3), t, 0.4)
            if i16 in (8,): mix_into(D, sy.kick(), t, 0.5)
            if i16 % 4 == 2: mix_into(D, sy.hat(), t, 0.35)
        elif mode == 'soft':
            if i16 % 8 == 0: [mix_into(M, sy.epiano(m, beat * 2, 0.6), t + 0.05 * j) for j, m in enumerate(ch)]
        k += 1
    for s in P['segments']:                                       # drops: crash + boom
        if s['music'] == 'drop': mix_into(D, Sfx(5).get('boom'), s['_t0'], 0.8); mix_into(D, sy.hat(True) * 2.5, s['_t0'], 1.0)
    out = M * 0.9 + D * 0.85
    # hard mute 'stop' regions (with tiny fades)
    g = np.ones(n)
    for s in P['segments']:
        if s['music'] == 'stop':
            a, b = int(s['_t0'] * SR), int(s['_t1'] * SR); g[a:b] = 0
    g = np.convolve(g, np.ones(480) / 480, 'same')
    out = out * g
    fade = np.ones(n); i0 = int((T - 1.2) * SR); i1 = int(T * SR); fade[i0:i1] = np.linspace(1, 0, i1 - i0); fade[i1:] = 0
    return np.stack([out, out], 1)[:int(T * SR)] * fade[:int(T * SR), None]

class Sfx:
    """original meme-style sound effects (synthesised, no samples)"""
    def __init__(s, seed=9): s.rng = np.random.default_rng(seed)
    def get(s, name):
        r = s.rng; t = lambda d: np.arange(int(d * SR)) / SR
        if name == 'pop':
            x = t(0.09); return np.sin(2 * np.pi * (900 - 5000 * x) * x) * np.exp(-x * 45) * 0.8
        if name == 'boing':
            x = t(0.55); f = 180 + 120 * np.sin(2 * np.pi * 11 * x) * np.exp(-x * 4) + 160 * x
            return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-x * 4) * 0.7
        if name == 'whoosh':
            x = t(0.5); u = x / 0.5; n = r.standard_normal(len(x))
            return (_bp(n, 300, 1500) * (1 - u) + _bp(n, 1500, 7000) * u) * np.sin(np.pi * u) ** 2 * 0.9
        if name == 'ding':
            x = t(1.2); return sum(np.sin(2 * np.pi * f * x) * np.exp(-x * d) * a for f, d, a in [(1568, 3, .5), (3136, 5, .2), (4700, 8, .1)])
        if name == 'boom':
            x = t(1.4); return np.tanh(2.2 * np.sin(2 * np.pi * (38 + 60 * np.exp(-x * 10)) * x)) * np.exp(-x * 2.6) * 0.9
        if name == 'scratch':
            x = t(0.45); f = 300 + 900 * np.abs(np.sin(2 * np.pi * 3.2 * x))
            return _bp(r.standard_normal(len(x)), 400, 3500) * (0.5 + 0.5 * np.sin(2 * np.pi * np.cumsum(f) / SR)) * np.exp(-x * 2) * 0.7
        if name == 'sizzle':
            x = t(2.0); return _bp(r.standard_normal(len(x)), 3000, 11000) * (0.6 + 0.4 * (r.random(len(x)) > 0.97)) * np.minimum(1, x / 0.2) * np.minimum(1, (2 - x) / 0.4) * 0.35
        if name == 'crunch':
            x = t(0.35); e = np.zeros(len(x))
            for k in range(7): i = int(r.uniform(0, 0.25) * SR); e[i:] += np.exp(-np.arange(len(x) - i) / SR * 60) * r.uniform(0.4, 1)
            return _bp(r.standard_normal(len(x)), 800, 6000) * e * 0.6
        if name == 'drumroll':
            x = t(1.6); y = np.zeros(len(x)); sn = Synth(4).snare()
            k = 0.0
            while k < 1.5: mix_into(y, sn * 0.5, k, 0.3 + 0.7 * k / 1.5); k += 0.06 - 0.025 * k / 1.5
            return y
        if name == 'tada':
            y = np.zeros(int(1.4 * SR))
            for j, m in enumerate([72, 76, 79, 84]): mix_into(y, Synth().epiano(m, 1.0, 1.6), j * 0.07)
            return y
        if name == 'bonk':
            x = t(0.25); return (np.sin(2 * np.pi * 520 * x) + 0.5 * np.sin(2 * np.pi * 1310 * x)) * np.exp(-x * 30) * 0.8
        if name == 'slide_up' or name == 'slide_down':
            x = t(0.7); u = x / 0.7; f = 400 + 900 * (u if name == 'slide_up' else 1 - u)
            return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * u) * 0.45
        if name == 'kaching':
            y = np.zeros(int(1.0 * SR)); mix_into(y, s.get('bonk') * 0.5, 0)
            for j, f in enumerate([2093, 2637]): x = t(0.8); mix_into(y, np.sin(2 * np.pi * f * x) * np.exp(-x * 5) * 0.4, 0.08 + j * 0.07)
            return y
        if name == 'heartbeat':
            x = t(0.6); y = np.zeros(len(x)); b = np.sin(2 * np.pi * 55 * t(0.15)) * np.exp(-t(0.15) * 22)
            mix_into(y, b, 0); mix_into(y, b * 0.7, 0.22); return y
        if name == 'tick':
            x = t(0.03); return _bp(r.standard_normal(len(x)), 3000, 9000) * np.exp(-x * 200)
        if name == 'riser':
            x = t(1.5); return _bp(r.standard_normal(len(x)), 800, 8000) * (x / 1.5) ** 2.2 * 0.6
        raise ValueError('unknown sfx ' + name)

SFX_NAMES = 'pop boing whoosh ding boom scratch sizzle crunch drumroll tada bonk slide_up slide_down kaching heartbeat tick riser'.split()

def build_sfx(P):
    T = P['_T']; n = int(T * SR); y = np.zeros(n); fx = Sfx()
    for s in P['segments']:
        for item in s.get('sfx', []):
            name, _, off = item.partition('@'); g = 1.0
            if '*' in name: name, gg = name.split('*'); g = float(gg)
            mix_into(y, fx.get(name) * 0.8 * g, s['_t0'] + float(off or 0))
        if s['music'] == 'stop' and s['_i'] and P['segments'][s['_i'] - 1]['music'] != 'stop' and s.get('auto_scratch', True):
            mix_into(y, fx.get('scratch') * 0.7, s['_t0'] - 0.1)
    return np.stack([y, y], 1)

def build_nat(P):
    T = P['_T']; n = int(T * SR); out = np.zeros((n, 2)); voice = np.zeros(n)
    gains = {'nat': 0.55, 'loud': 1.0, 'asmr': 1.25, 'mute': 0}
    for s in P['segments']:
        g = gains.get(s['audio'], 0.5)
        if not g or s['src'].startswith('#'): continue
        apath = P.get('_amap', {}).get(s['_path'], s['_path'])
        if apath == s['_path'] and not probe(s['_path'])['audio']: continue
        dur = s['dur'] if s['fx'] in ('normal', 'freeze') else (s['dur'] * s.get('ramp_at', 0.4) if s['fx'] == 'ramp' else 0)
        if dur <= 0: continue           # slow-mo: natural audio muted (music + sfx carry it)
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f"{s['in']:.3f}", '-t', f'{dur:.3f}', '-i', apath, '-vn', '-ac', '2', '-ar', str(SR),
                            '-af', 'highpass=f=70,afftdn=nf=-25' if s['audio'] in ('loud', 'asmr') else 'highpass=f=70', '-f', 'f32le', '-'], capture_output=True)
        a = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64)
        if not len(a): continue
        m = len(a); fd = min(int(0.05 * SR), m // 2); env = np.ones(m); env[:fd] = np.linspace(0, 1, fd); env[-fd:] = np.linspace(1, 0, fd)
        i = int(s['_t0'] * SR); j = min(n, i + m)
        out[i:j] += (a * env[:, None])[:j - i] * g
        if s['audio'] in ('loud', 'asmr'): voice[i:j] += np.abs(a[:j - i, 0]) * g
    for v in P.get('voice', []):
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f"{v['in']:.3f}", '-t', f"{v['dur']:.3f}", '-i', v['_path'], '-vn', '-ac', '2', '-ar', str(SR),
                            '-af', P.get('voice_af', 'highpass=f=85,afftdn=nf=-28,acompressor=threshold=0.08:ratio=3:attack=5:release=120:makeup=2,'
                                                     'equalizer=f=3000:t=q:w=1.2:g=3'), '-f', 'f32le', '-'], capture_output=True)
        a = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64)
        if not len(a): continue
        m = len(a); fd = min(int(0.03 * SR), m // 2); env = np.ones(m); env[:fd] = np.linspace(0, 1, fd); env[-fd:] = np.linspace(1, 0, fd)
        i = int(v['_at'] * SR); j = min(n, i + m)
        out[i:j] += (a * env[:, None])[:j - i] * v.get('gain', 1.0) * P.get('voice_gain', 1.0)
    return out

def wav(path, x):
    x = np.clip(x, -1, 1); a = (x * 32767).astype('<i2')
    import wave
    with wave.open(path, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(a.tobytes())

def mix(P, work, music_path, out_wav, gain_db=None):
    pre = out_wav.replace('.wav', '_pre.wav')
    run(['ffmpeg', '-y', '-v', 'error', '-i', music_path, '-i', os.path.join(work, 'nat.wav'), '-i', os.path.join(work, 'sfx.wav'), '-filter_complex',
         "[1:a]asplit=2[nk][no];[0:a][nk]sidechaincompress=threshold=0.025:ratio=7:attack=15:release=350[md];"
         "[md][no][2:a]amix=inputs=3:normalize=0:duration=first[m]", '-map', '[m]', '-c:a', 'pcm_s16le', pre])
    if gain_db is None:
        r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', pre, '-af', 'ebur128', '-f', 'null', '-'], capture_output=True, text=True).stderr
        I = [float(l.split()[1]) for l in r.splitlines() if l.strip().startswith('I:')][-1]
        gain_db = -14.0 - I
    run(['ffmpeg', '-y', '-v', 'error', '-i', pre, '-af', f"volume={gain_db}dB,aresample=192000,alimiter=limit=0.80:level=false:attack=2:release=60,aresample=48000",
         '-c:a', 'pcm_s16le', out_wav])
    return gain_db

# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('project'); ap.add_argument('--only', default='')
    ap.add_argument('--plan', action='store_true'); ap.add_argument('--skip-video', action='store_true')
    a = ap.parse_args()
    P = load(a.project); print(plan(P))
    if a.plan: return
    base = P['_base']; work = os.path.join(base, P.get('work', 'work')); SEG = os.path.join(work, 'seg'); os.makedirs(SEG, exist_ok=True)
    out = os.path.join(base, P.get('out', 'out/food_tiktok.mp4')); os.makedirs(os.path.dirname(out), exist_ok=True)
    only = {int(x) for x in a.only.split(',') if x.strip()}
    if not a.skip_video:
        from concurrent.futures import ThreadPoolExecutor
        todo = [s for s in P['segments'] if not only or s['_i'] in only]
        with ThreadPoolExecutor(3) as ex: list(ex.map(lambda s: render_seg(s, P, SEG), todo))
        lst = os.path.join(SEG, 'list.txt')
        open(lst, 'w').write(''.join(f"file 's{s['_i']:02d}.mp4'\n" for s in P['segments']))
        run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', os.path.join(work, 'base.mp4')])
        fx_pass(P, os.path.join(work, 'base.mp4'), os.path.join(work, 'base_fx.mp4'))
    build_ass(P, os.path.join(work, 'text.ass'))
    wav(os.path.join(work, 'sfx.wav'), build_sfx(P)); wav(os.path.join(work, 'nat.wav'), build_nat(P))
    T = P['_T']
    if P['music'] == 'auto':
        wav(os.path.join(work, 'music.wav'), build_music(P) * 0.8); mus = os.path.join(work, 'music.wav')
    elif P['music'] == 'none':
        wav(os.path.join(work, 'music.wav'), np.zeros((int(T * SR), 2))); mus = os.path.join(work, 'music.wav')
    else:
        mus = P['music'] if os.path.isabs(P['music']) else os.path.join(base, P['music'])
    silent = os.path.join(work, 'silence.wav'); wav(silent, np.zeros((int(T * SR), 2)))
    g = mix(P, work, mus, os.path.join(work, 'mix_full.wav'))
    mix(P, work, silent, os.path.join(work, 'mix_nomusic.wav'), gain_db=g)
    vf = (f"subtitles={os.path.join(work, 'text.ass')}:fontsdir={FONTS},"
          f"drawbox=x=0:y=0:w='iw*t/{T:.3f}':h=8:color=0xFFD200@0.9:t=fill,format=yuv420p") if P.get('progress', True) else \
         f"subtitles={os.path.join(work, 'text.ass')}:fontsdir={FONTS},format=yuv420p"
    vid = os.path.join(work, 'video_only.mp4')
    run(['ffmpeg', '-y', '-v', 'error', '-i', os.path.join(work, 'base_fx.mp4'), '-vf', vf, '-c:v', 'libx264', '-preset', 'medium', '-crf', '19',
         '-maxrate', '14M', '-bufsize', '28M', '-profile:v', 'high', '-pix_fmt', 'yuv420p', '-r', str(FPS), '-t', f'{T:.3f}', vid])
    for wv, o in [('mix_full.wav', out), ('mix_nomusic.wav', out.replace('.mp4', '_ไม่มีเพลง.mp4'))]:
        run(['ffmpeg', '-y', '-v', 'error', '-i', vid, '-i', os.path.join(work, wv), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac',
             '-b:a', '192k', '-movflags', '+faststart', '-t', f'{T:.3f}', o])
    open(os.path.join(work, 'timeline.txt'), 'w').write(plan(P))
    print('done ->', out)

if __name__ == '__main__':
    main()
