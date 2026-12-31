#!/usr/bin/env python3
"""cover.py — TikTok cover (1080x1920) in Thai food-review style.

  python3 cover.py cover.json                 # layers from JSON (see ../references/example_cover.json)
  python3 cover.py --video clip.mov --t 3.2 --preset search --title "ชื่อร้าน" --sub "อาหารอีสานแซ่บ" --loc "ชื่อสถานที่" -o cover.jpg

Writes cover.jpg + cover_grid_check.jpg (the 3:4 crop TikTok shows on the profile grid, with the safe area marked).
"""
import os, sys, json, argparse, subprocess, tempfile
import numpy as np
from PIL import Image, ImageOps, ImageEnhance, ImageFilter, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textfx as tx

W, H = 1080, 1920
TONEMAP = ("zscale=t=linear:npl=150:tin=arib-std-b67:pin=bt2020:min=bt2020nc,format=gbrpf32le,"
           "zscale=p=bt709,tonemap=tonemap=mobius:param=0.3:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")

def grab(video, t):
    trc = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=color_transfer', '-of', 'csv=p=0', video],
                         capture_output=True, text=True).stdout
    vf = (TONEMAP + ',') if 'arib' in trc else ''
    out = tempfile.mktemp(suffix='.png')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(t), '-i', video, '-frames:v', '1', '-vf', vf + 'format=rgb24', out], check=True)
    return Image.open(out).convert('RGB')

def base_image(spec):
    im = grab(spec['video'], spec.get('t', 0)) if spec.get('video') else ImageOps.exif_transpose(Image.open(spec['src'])).convert('RGB')
    if spec.get('crop'):                            # fractional crop box [x0,y0,x1,y1]
        x0, y0, x1, y1 = spec['crop']; im = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
    im = ImageOps.fit(im, (W, H), centering=(spec.get('cx', 0.5), spec.get('cy', 0.5)), method=Image.LANCZOS)
    im = ImageEnhance.Color(im).enhance(spec.get('sat', 1.25)); im = ImageEnhance.Contrast(im).enhance(1.08)
    im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=70, threshold=2))
    return im

def cutout_pop(im, outline=16):
    from rembg import remove, new_session
    m = remove(im.resize((540, 960)), session=new_session('isnet-general-use'), only_mask=True).resize((W, H))
    a = np.asarray(m).astype(np.float32) / 255; a = np.clip((a - 0.2) / 0.6, 0, 1)
    import cv2
    hard = (a > 0.4).astype(np.uint8) * 255; ring = cv2.dilate(hard, np.ones((outline * 2 + 1,) * 2, np.uint8))
    ring = cv2.GaussianBlur(ring, (0, 0), 1.5)
    bg = im.filter(ImageFilter.GaussianBlur(6)); bg = ImageEnhance.Brightness(bg).enhance(0.8)
    out = bg.convert('RGBA')
    sh = Image.fromarray(ring).filter(ImageFilter.GaussianBlur(14)); shadow = Image.new('RGBA', (W, H), (0, 0, 0, 0)); shadow.putalpha(sh.point(lambda v: v * 0.55))
    out.alpha_composite(shadow, (8, 14))
    white = Image.new('RGBA', (W, H), (255, 255, 255, 0)); white.putalpha(Image.fromarray(ring)); out.alpha_composite(white)
    fg = im.convert('RGBA'); fg.putalpha(Image.fromarray((a * 255).astype(np.uint8))); out.alpha_composite(fg)
    return out.convert('RGB')

_SESS = {}
def cut_layer(L, base_dir='.'):
    """cutout sticker from another frame/photo: {type:'cut', video|src, t, crop:[x0,y0,x1,y1], h, outline, rot}"""
    from rembg import remove, new_session
    import cv2
    src = L.get('video') or L.get('src')
    im = grab(src, L.get('t', 0)) if L.get('video') else ImageOps.exif_transpose(Image.open(src)).convert('RGB')
    if L.get('crop'):
        x0, y0, x1, y1 = L['crop']; im = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
    im = ImageEnhance.Color(im).enhance(L.get('sat', 1.2)); im = im.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    sess = _SESS.setdefault('s', new_session('isnet-general-use'))
    a = np.asarray(remove(im, session=sess, only_mask=True)).astype(np.float32) / 255; a = np.clip((a - 0.25) / 0.5, 0, 1)
    k = L.get('h', 900) / im.height; w2, h2 = int(im.width * k), int(im.height * k)
    im = im.resize((w2, h2), Image.LANCZOS); a = cv2.resize(a, (w2, h2))
    o = L.get('outline', 14); pad = o * 3
    A = np.zeros((h2 + 2 * pad, w2 + 2 * pad), np.float32); A[pad:pad + h2, pad:pad + w2] = a
    ring = cv2.GaussianBlur(cv2.dilate((A > 0.4).astype(np.uint8) * 255, np.ones((2 * o + 1,) * 2, np.uint8)), (0, 0), 1.2)
    out = Image.new('RGBA', (w2 + 2 * pad, h2 + 2 * pad), (0, 0, 0, 0))
    sh = Image.new('RGBA', out.size, (0, 0, 0, 0)); sh.putalpha(Image.fromarray(ring).filter(ImageFilter.GaussianBlur(12)).point(lambda v: v * 0.5))
    out.alpha_composite(sh, (6, 12))
    wr = Image.new('RGBA', out.size, (255, 255, 255, 0)); wr.putalpha(Image.fromarray(ring)); out.alpha_composite(wr)
    fg = Image.new('RGBA', out.size, (0, 0, 0, 0)); fg.paste(im, (pad, pad)); fg.putalpha(Image.fromarray((A * 255).astype(np.uint8)))
    out.alpha_composite(fg)
    return tx.rot(out, L.get('rot', 0))

def place(canvas, layer):
    st = cut_layer(layer) if layer.get('type') == 'cut' else tx.make(layer); x, y = layer.get('x', 540), layer.get('y', 400)
    canvas.alpha_composite(st, (int(x - st.width / 2), int(y - st.height / 2)))

PRESETS = {   # ordered layers; {title}/{sub}/{loc}/{banner} filled from CLI
    'search': [dict(type='pill', text='{title}', y=330, rot=-2, size=118), dict(type='highlight', text='{sub}', y=505, rot=-2, size=96),
               dict(type='sparkle', x=95, y=250, size=110), dict(type='chip', text='{loc}', y=640, size=76)],
    'banner': [dict(type='banner', text='{banner}', y=250, rot=-2), dict(type='boxed', text='{title}', y=430, rot=-5, size=170),
               dict(type='chip', text='{loc}', y=610, size=76)],
    'shout':  [dict(type='headline', text='{title}', y=330, rot=-2, size=150, fill='E8262B', inner='FFFFFF', outer='E8262B'),
               dict(type='boxed', text='{sub}', y=510, rot=-8, size=120, fill='FFFFFF', outer='111111'), dict(type='chip', text='{loc}', y=680, size=76)],
    'spicy':  [dict(type='headline', text='{title}', y=330, rot=-3, size=170), dict(type='highlight', text='{sub}', y=520, size=90, fg='FFFFFF', marker='E8262B', stroke='111111'),
               dict(type='burst', x=110, y=470, size=170), dict(type='emoji', e='🥵', x=960, y=470, size=130), dict(type='chip', text='{loc}', y=660, size=76)],
}

def build(spec, out):
    im = base_image(spec)
    if spec.get('cutout'): im = cutout_pop(im)
    if spec.get('bg_blur'): im = ImageEnhance.Brightness(im.filter(ImageFilter.GaussianBlur(spec['bg_blur']))).enhance(spec.get('bg_dim', 0.85))
    if spec.get('top_shade', True):                 # darken top so text pops
        g = Image.linear_gradient('L').resize((W, H)).point(lambda v: int(150 * max(0, 1 - v / 110)))
        sh = Image.new('RGBA', (W, H), (0, 0, 0, 0)); sh.putalpha(g); im = im.convert('RGBA'); im.alpha_composite(sh)
    canvas = im.convert('RGBA')
    for L in spec['layers']:
        if L.get('text', 'x') == '': continue
        place(canvas, L)
    rgb = canvas.convert('RGB'); rgb.save(out, quality=95)
    # grid check: TikTok profile grid shows the centre 3:4 (1080x1440)
    chk = rgb.copy(); d = ImageDraw.Draw(chk, 'RGBA')
    d.rectangle([0, 0, W, 240], fill=(0, 0, 0, 150)); d.rectangle([0, 1680, W, H], fill=(0, 0, 0, 150))
    d.rectangle([0, 240, W - 1, 1680], outline=(0, 255, 120, 255), width=5)
    chk.resize((540, 960)).save(out.replace('.jpg', '_grid_check.jpg'), quality=85)
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('spec', nargs='?')
    ap.add_argument('--video'); ap.add_argument('--src'); ap.add_argument('--t', type=float, default=0)
    ap.add_argument('--preset', default='search'); ap.add_argument('--title', default=''); ap.add_argument('--sub', default='')
    ap.add_argument('--loc', default=''); ap.add_argument('--banner', default=''); ap.add_argument('--cutout', action='store_true')
    ap.add_argument('--cx', type=float, default=0.5); ap.add_argument('-o', '--out', default='cover.jpg')
    a = ap.parse_args()
    if a.spec:
        spec = json.load(open(a.spec)); out = spec.get('out', a.out)
    else:
        fill = dict(title=a.title, sub=a.sub, loc=a.loc, banner=a.banner)
        layers = [{k: (v.format(**fill) if isinstance(v, str) else v) for k, v in L.items()} for L in PRESETS[a.preset]]
        spec = dict(video=a.video, src=a.src, t=a.t, cutout=a.cutout, cx=a.cx, layers=layers); out = a.out
    print(build(spec, out))

if __name__ == '__main__':
    main()
