#!/usr/bin/env python3
"""logofx.py — channel-logo intro sting + outro end card (vertical 1080x1920, 30fps), PIL + numpy.

  python3 logofx.py intro  logo.png out_intro.mp4 --bg frame.jpg --dur 1.4 --color E8262B
  python3 logofx.py outro  logo.png out_outro.mp4 --bg frame.jpg --dur 4.0 --line1 "ฝากกดติดตามด้วยนะ" --line2 "แล้วเจอกันคลิปหน้า"

Intro: rotating light rays, elastic scale-in, shockwave ring, diagonal shine sweep, then a zoom-through into the next shot.
Outro: logo bob + shine, follow button pill, two text lines, sparkle particles.
The logo must be a PNG with transparency (the user's own channel logo).
"""
import os, sys, math, argparse, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps, ImageEnhance
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textfx as tx

W, H, FPS = 1080, 1920, 30

def ease_out_back(u, s=1.9):
    u = min(max(u, 0), 1) - 1; return 1 + (s + 1) * u ** 3 + s * u ** 2

def ease(u): u = min(max(u, 0), 1); return u * u * (3 - 2 * u)

def hexrgb(h): h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

def bg_plate(bg, color):
    if bg:
        im = ImageOps.fit(Image.open(bg).convert('RGB'), (W, H)).filter(ImageFilter.GaussianBlur(28))
        im = ImageEnhance.Brightness(im).enhance(0.45)
    else:
        im = Image.new('RGB', (W, H), (20, 10, 10))
    tint = Image.new('RGB', (W, H), color); return Image.blend(im, tint, 0.35)

def rays(t, color, n=16, cx=W / 2, cy=H * 0.42, alpha=90):
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); R = 1700; a0 = t * 0.6
    for k in range(n):
        a = a0 + 2 * math.pi * k / n; b = a + math.pi / n * 0.55
        d.polygon([(cx, cy), (cx + R * math.cos(a), cy + R * math.sin(a)), (cx + R * math.cos(b), cy + R * math.sin(b))],
                  fill=(255, 255, 255, alpha) if k % 2 else color + (alpha,))
    return lay.filter(ImageFilter.GaussianBlur(3))

def shine(logo, u, width=0.16):
    """diagonal white sweep clipped to logo alpha; u in 0..1 = sweep position"""
    w, h = logo.size; yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    pos = (xx / w + yy / h) / 2; c = -0.2 + 1.4 * u
    band = np.clip(1 - np.abs(pos - c) / width, 0, 1) ** 1.5
    a = np.asarray(logo)[..., 3].astype(np.float32) / 255
    s = np.zeros((h, w, 4), np.uint8); s[..., :3] = 255; s[..., 3] = (band * a * 200).astype(np.uint8)
    out = logo.copy(); out.alpha_composite(Image.fromarray(s, 'RGBA')); return out

def ring(t, cx, cy, color):
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    r = 120 + 900 * ease(t); a = int(255 * max(0, 1 - t) ** 1.5); wdt = max(2, int(26 * (1 - t)))
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color + (a,), width=wdt)
    return lay

def particles(t, seed=3, n=40, color=(255, 230, 120)):
    rng = np.random.default_rng(seed); lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for k in range(n):
        x0, y0 = rng.uniform(0, W), rng.uniform(0, H); sp = rng.uniform(40, 140); ph = rng.uniform(0, 6.28); s = rng.uniform(4, 11)
        x = x0 + 30 * math.sin(t * 1.5 + ph); y = (y0 - sp * t) % H; a = int(150 + 100 * math.sin(t * 4 + ph))
        d.ellipse([x - s, y - s, x + s, y + s], fill=color + (max(0, a),))
    return lay.filter(ImageFilter.GaussianBlur(1.2))

def encode(frames_iter, out, n):
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-frames:v', str(n), '-c:v', 'libx264', '-crf', '15', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for im in frames_iter: p.stdin.write(np.asarray(im.convert('RGB')).tobytes())
    p.stdin.close(); p.wait(); return out

def intro(logo_path, out, bg=None, dur=1.4, color='E8262B', next_frame=None):
    col = hexrgb(color); n = int(round(dur * FPS)); base = bg_plate(bg, col)
    logo0 = Image.open(logo_path).convert('RGBA'); L = 820; logo0 = logo0.resize((L, int(logo0.height * L / logo0.width)), Image.LANCZOS)
    nxt = Image.open(next_frame).convert('RGB').resize((W, H)) if next_frame else None
    cx, cy = W / 2, H * 0.44
    def frames():
        for f in range(n):
            t = f / FPS; u = f / max(n - 1, 1)
            im = base.copy().convert('RGBA'); im.alpha_composite(rays(t, col, alpha=int(70 * ease(u / 0.2))))
            if 0.12 < u < 0.75: im.alpha_composite(ring((u - 0.12) / 0.5, cx, cy, (255, 255, 255)))
            sc = ease_out_back(u / 0.38) * 1.0; rot = -10 * (1 - ease(u / 0.38))
            out_zoom = 1 + 3.2 * ease((u - 0.82) / 0.18) ** 2               # zoom-through at the end
            sc *= out_zoom
            lg = shine(logo0, (u - 0.38) / 0.35) if 0.36 < u < 0.78 else logo0
            if sc > 0.02:
                g = lg.resize((max(1, int(lg.width * sc)), max(1, int(lg.height * sc))), Image.BILINEAR).rotate(rot, resample=Image.BICUBIC, expand=True)
                sh = Image.new('RGBA', g.size, (0, 0, 0, 0)); sh.putalpha(g.getchannel('A').point(lambda v: v * 0.5))
                im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)), (int(cx - g.width / 2 + 14), int(cy - g.height / 2 + 22)))
                fade = 1 - ease((u - 0.88) / 0.12)
                if fade < 1: g.putalpha(g.getchannel('A').point(lambda v: int(v * fade)))
                im.alpha_composite(g, (int(cx - g.width / 2), int(cy - g.height / 2)))
            if u < 0.08: im = Image.blend(im.convert('RGB'), Image.new('RGB', (W, H), 'white'), 0.8 * (1 - u / 0.08)).convert('RGBA')
            if nxt is not None and u > 0.86:                                  # reveal next shot through the zoom
                im = Image.blend(im.convert('RGB'), nxt, ease((u - 0.86) / 0.14)).convert('RGBA')
            yield im
    return encode(frames(), out, n)

def outro(logo_path, out, bg=None, dur=4.0, color='E8262B', line1='ฝากกดติดตามด้วยนะ', line2='แล้วเจอกันคลิปหน้า'):
    col = hexrgb(color); n = int(round(dur * FPS)); base = bg_plate(bg, col)
    logo0 = Image.open(logo_path).convert('RGBA'); L = 700; logo0 = logo0.resize((L, int(logo0.height * L / logo0.width)), Image.LANCZOS)
    btn = tx.pill('กดติดตาม', 96, text_fill=tx.WHITE, text_stroke=tx.C('7A0C0C'), bg=tx.C(color), border=tx.WHITE, icon='🔔')
    t1 = tx.headline(line1, 92, fill=tx.YELLOW); t2 = tx.text_layers(line2, 74, fill=tx.WHITE, strokes=((7, tx.DARK),), shadow=(4, 6, (0, 0, 0, 150)))
    cx, cy = W / 2, 700
    def frames():
        for f in range(n):
            t = f / FPS; u = f / max(n - 1, 1)
            im = base.copy().convert('RGBA'); im.alpha_composite(rays(t, col, cy=cy, alpha=55)); im.alpha_composite(particles(t))
            sc = ease_out_back(t / 0.5); bob = 10 * math.sin(t * 3)
            lg = shine(logo0, ((t - 0.6) % 2.2) / 0.8) if t > 0.6 else logo0
            if sc > 0.02:
                g = lg.resize((max(1, int(lg.width * sc)), max(1, int(lg.height * sc))), Image.BILINEAR)
                im.alpha_composite(g, (int(cx - g.width / 2), int(cy - g.height / 2 + bob)))
            for k, (img, y, t0) in enumerate([(t1, 1180, 0.35), (btn, 1340, 0.6), (t2, 1500, 0.8)]):
                v = ease_out_back((t - t0) / 0.35)
                if v <= 0.02: continue
                pulse = 1 + (0.04 * math.sin(t * 6) if img is btn and t > 1.2 else 0)
                g = img.resize((max(1, int(img.width * v * pulse)), max(1, int(img.height * v * pulse))), Image.BILINEAR)
                im.alpha_composite(g, (int(W / 2 - g.width / 2), int(y - g.height / 2)))
            fade = ease((u - 0.9) / 0.1)
            if fade > 0: im = Image.blend(im.convert('RGB'), Image.new('RGB', (W, H), 'black'), fade).convert('RGBA')
            yield im
    return encode(frames(), out, n)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('kind', choices=['intro', 'outro']); ap.add_argument('logo'); ap.add_argument('out')
    ap.add_argument('--bg'); ap.add_argument('--next'); ap.add_argument('--dur', type=float); ap.add_argument('--color', default='E8262B')
    ap.add_argument('--line1', default='ฝากกดติดตามด้วยนะ'); ap.add_argument('--line2', default='แล้วเจอกันคลิปหน้า')
    a = ap.parse_args()
    if a.kind == 'intro': print(intro(a.logo, a.out, a.bg, a.dur or 1.4, a.color, a.next))
    else: print(outro(a.logo, a.out, a.bg, a.dur or 4.0, a.color, a.line1, a.line2))
