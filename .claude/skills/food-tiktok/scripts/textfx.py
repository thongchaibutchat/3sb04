"""textfx.py — Thai food-TikTok text stickers (PIL + raqm), shared by cover.py and foodcut.py.

Looks modelled on common Thai food-review covers: shop name in a white "search bar" pill, red banner,
yellow-marker sub line, 📍 location chip, chunky double-outlined headline, emoji stickers.
Every renderer returns a tight RGBA PIL image.
"""
import os, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
FD = os.path.abspath(os.path.join(HERE, '..', 'assets', 'fonts'))
EMOJI_FONT = '/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf'
_fc = {}

def font(size, weight='Black'):
    k = (size, weight)
    if k not in _fc: _fc[k] = ImageFont.truetype(os.path.join(FD, f'Kanit-{weight}.ttf'), size)
    return _fc[k]

def C(c):
    if isinstance(c, (tuple, list)): return tuple(c) + ((255,) if len(c) == 3 else ())
    c = c.lstrip('#'); return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (255,)

YELLOW, RED, WHITE, BLACK, DARK = C('FFD400'), C('E8262B'), C('FFFFFF'), C('111111'), C('2B1A12')

def _bbox(txt, f, sw=0):
    d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    return d.textbbox((0, 0), txt, font=f, stroke_width=sw)

def text_layers(txt, size=140, fill=YELLOW, strokes=((10, DARK), (24, WHITE)), shadow=(8, 12, (0, 0, 0, 150)), weight='Black', blur=0):
    """multi-outline text: strokes listed inner->outer; shadow = (dx, dy, rgba) of the outer silhouette"""
    f = font(size, weight); maxs = max([s for s, _ in strokes] + [0])
    x0, y0, x1, y1 = _bbox(txt, f, maxs)
    pad = maxs + 30; w, h = x1 - x0 + 2 * pad + abs(shadow[0] if shadow else 0), y1 - y0 + 2 * pad + abs(shadow[1] if shadow else 0)
    org = (pad - x0, pad - y0)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    if shadow:
        sh = Image.new('RGBA', (w, h), (0, 0, 0, 0)); ImageDraw.Draw(sh).text((org[0] + shadow[0], org[1] + shadow[1]), txt, font=f,
                                                                               fill=C(shadow[2]), stroke_width=maxs, stroke_fill=C(shadow[2]))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(blur)) if blur else sh)
    d = ImageDraw.Draw(im)
    for sw, col in sorted(strokes, key=lambda s: -s[0]):
        d.text(org, txt, font=f, fill=C(col), stroke_width=sw, stroke_fill=C(col))
    d.text(org, txt, font=f, fill=C(fill))
    return im.crop(im.getbbox())

def rot(im, deg):
    return im.rotate(deg, resample=Image.BICUBIC, expand=True) if deg else im

def emoji(e, size=120):
    try:
        f = ImageFont.truetype(EMOJI_FONT, 109)
        im = Image.new('RGBA', (160, 160), (0, 0, 0, 0)); ImageDraw.Draw(im).text((10, 10), e, font=f, embedded_color=True)
        im = im.crop(im.getbbox()); k = size / max(im.size)
        return im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))), Image.LANCZOS)
    except Exception:
        return Image.new('RGBA', (1, 1))

def search_icon(d=84):
    im = Image.new('RGBA', (d, d), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
    g.ellipse([0, 0, d - 1, d - 1], fill=C('2F6BFF'))
    r = d * 0.2; cx = cy = d * 0.45
    g.ellipse([cx - r, cy - r, cx + r, cy + r], outline=WHITE, width=max(3, d // 14))
    g.line([(cx + r * 0.7, cy + r * 0.7), (d * 0.72, d * 0.72)], fill=WHITE, width=max(4, d // 11))
    return im

def pill(txt, size=120, text_fill=YELLOW, text_stroke=DARK, bg=WHITE, border=DARK, icon='search', pad=(46, 22)):
    """white rounded 'search bar' with the shop name (ref: shop-name cover)"""
    t = text_layers(txt, size, fill=text_fill, strokes=((max(6, size // 14), text_stroke),), shadow=None)
    ic = search_icon(int(t.height * 0.62)) if icon == 'search' else (emoji(icon, int(t.height * 0.7)) if icon else None)
    w = t.width + 2 * pad[0] + (ic.width + 24 if ic else 0); h = t.height + 2 * pad[1]
    im = Image.new('RGBA', (w + 24, h + 24), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([10, 14, w + 14, h + 14], h // 2, fill=(0, 0, 0, 110))          # drop shadow
    d.rounded_rectangle([4, 4, w + 4, h + 4], h // 2, fill=C(bg), outline=C(border), width=7)
    im.alpha_composite(t, (4 + pad[0], 4 + pad[1]))
    if ic: im.alpha_composite(ic, (4 + w - pad[0] - ic.width + 10, 4 + (h - ic.height) // 2))
    return im

def banner(txt, size=78, bg=RED, fg=WHITE, border=WHITE):
    """red rounded banner with white text (ref: 'ตลาดเปิดใหม่…')"""
    t = text_layers(txt, size, fill=fg, strokes=((5, C('7A0C0C')),), shadow=None, weight='ExtraBold')
    w, h = t.width + 70, t.height + 34
    im = Image.new('RGBA', (w + 20, h + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([8, 12, w + 8, h + 12], h // 2, fill=(0, 0, 0, 120))
    d.rounded_rectangle([2, 2, w + 2, h + 2], h // 2, fill=C(bg), outline=C(border), width=8)
    im.alpha_composite(t, (2 + 35, 2 + 17)); return im

def highlight(txt, size=96, fg=RED, marker=YELLOW, stroke=WHITE):
    """sub line on a yellow marker band (ref: 'อาหารอีสานแซ่บ')"""
    t = text_layers(txt, size, fill=fg, strokes=((9, stroke),), shadow=(4, 6, (0, 0, 0, 120)))
    im = Image.new('RGBA', (t.width + 40, t.height + 20), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, int(t.height * 0.42), t.width + 40, t.height + 10], 18, fill=C(marker))
    im.alpha_composite(t, (20, 0)); return im

def chip(txt, size=62, icon='📍', bg=WHITE, fg=DARK):
    """location chip (ref: '📍 โลตัสกาดคำเที่ยง')"""
    t = text_layers(txt, size, fill=fg, strokes=(), shadow=None, weight='Bold')
    ic = emoji(icon, int(size * 1.15)) if icon else None
    w = t.width + 60 + (ic.width + 14 if ic else 0); h = max(t.height, ic.height if ic else 0) + 30
    im = Image.new('RGBA', (w + 16, h + 16), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([6, 10, w + 6, h + 10], h // 2, fill=(0, 0, 0, 90))
    d.rounded_rectangle([2, 2, w + 2, h + 2], h // 2, fill=C(bg))
    x = 32
    if ic: im.alpha_composite(ic, (x, 2 + (h - ic.height) // 2)); x += ic.width + 14
    im.alpha_composite(t, (x, 2 + (h - t.height) // 2)); return im

def headline(txt, size=170, fill=YELLOW, inner=DARK, outer=WHITE):
    """chunky double outline (ref: 'ตำปากแตก', 'ซอยจุ๊บักใหญ่!!')"""
    return text_layers(txt, size, fill=fill, strokes=((max(8, size // 13), inner), (max(18, size // 6), outer)), shadow=(10, 14, (0, 0, 0, 140)))

def boxed(txt, size=150, fill=BLACK, outer=WHITE, box=None):
    """black text with white outline, optional tilted dark box behind (ref: 'ลานตั้งตู้')"""
    t = text_layers(txt, size, fill=fill, strokes=((max(14, size // 9), outer),), shadow=(10, 12, (0, 0, 0, 220)))
    return t

def sparkle(size=110, col=YELLOW):
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = size / 2; r = size / 2 - 4; q = r * 0.22
    pts = [(c, c - r), (c + q, c - q), (c + r, c), (c + q, c + q), (c, c + r), (c - q, c + q), (c - r, c), (c - q, c - q)]
    d.polygon(pts, fill=C(col), outline=DARK); return im

def burst(size=180, col=C('FF5A1F'), col2=YELLOW, n=12):
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(im); c = size / 2
    for rr, cc in [(c - 2, col), (c * 0.62, col2)]:
        pts = []
        for k in range(2 * n):
            a = math.pi * k / n; R = rr if k % 2 == 0 else rr * 0.55
            pts.append((c + R * math.cos(a), c + R * math.sin(a)))
        d.polygon(pts, fill=cc)
    return im

def make(layer):
    """layer dict -> RGBA image. type: pill|banner|highlight|chip|headline|boxed|emoji|sparkle|burst"""
    t = layer['type']; txt = layer.get('text', ''); s = layer.get('size')
    kw = {k: (C(v) if isinstance(v, str) and len(v.lstrip('#')) == 6 and k not in ('icon',) else v) for k, v in layer.items()
          if k in ('text_fill', 'text_stroke', 'bg', 'fg', 'border', 'marker', 'stroke', 'fill', 'inner', 'outer', 'icon', 'col')}
    if t == 'pill': im = pill(txt, s or 120, **kw)
    elif t == 'banner': im = banner(txt, s or 84, **kw)
    elif t == 'highlight': im = highlight(txt, s or 96, **kw)
    elif t == 'chip': im = chip(txt, s or 76, **kw)
    elif t == 'headline': im = headline(txt, s or 170, **kw)
    elif t == 'boxed': im = boxed(txt, s or 150, **kw)
    elif t == 'emoji': im = emoji(layer['e'], s or 120)
    elif t == 'sparkle': im = sparkle(s or 110)
    elif t == 'burst': im = burst(s or 180)
    else: raise ValueError(t)
    mw = layer.get('max_w', 1000)
    if im.width > mw: im = im.resize((mw, int(im.height * mw / im.width)), Image.LANCZOS)
    return rot(im, layer.get('rot', 0))
