"""Dựng hình: nền vũ trụ, vòng 12 con giáp, chữ động. Khổ 9:16 1080x1920."""
import calendar
import math
import os
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .knowledge import CHI, HAN

W, H = 1080, 1920
ASSETS = Path(__file__).resolve().parent.parent / "assets"
FONT_DIR = ASSETS / "fonts"
LORA = str(FONT_DIR / "Lora-Variable.ttf")
LORA_I = str(FONT_DIR / "Lora-Italic-Variable.ttf")
MONT = str(FONT_DIR / "Montserrat-Variable.ttf")
CJK = str(FONT_DIR / "NotoSerifCJK-ZodiacSubset.otf")

GOLD = (236, 200, 122)
CREAM = (246, 238, 222)
MUTED = (196, 188, 214)
RED = (232, 96, 84)
GREEN = (120, 200, 150)

_fc = {}


def font(path, size, var=None):
    key = (path, size, var)
    if key not in _fc:
        f = ImageFont.truetype(path, size)
        if var:
            f.set_variation_by_name(var)
        _fc[key] = f
    return _fc[key]


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"


# ------------------------------------------------------------------ chữ
def text_w(s, f, tracking=0):
    return f.getlength(s) + tracking * (len(s) - 1) if s else 0


def wrap(text, f, maxw, tracking=0):
    out = []
    for para in text.split("\n"):
        line = ""
        for w in para.split(" "):
            test = (line + " " + w).strip()
            if text_w(test, f, tracking) <= maxw or not line:
                line = test
            else:
                out.append(line)
                line = w
        out.append(line)
    return out


def text_img(text, f, fill, maxw=900, lh=1.3, tracking=0, glow=None):
    lines = wrap(text, f, maxw, tracking)
    asc, desc = f.getmetrics()
    lhpx = int(f.size * lh)
    pad = 40
    w = int(max(text_w(l, f, tracking) for l in lines)) + pad * 2
    h = lhpx * (len(lines) - 1) + asc + desc + pad * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, l in enumerate(lines):
        x = pad + (w - 2 * pad - text_w(l, f, tracking)) / 2
        y = pad + i * lhpx
        if tracking:
            for ch in l:
                d.text((x, y), ch, font=f, fill=fill + (255,))
                x += f.getlength(ch) + tracking
        else:
            d.text((x, y), l, font=f, fill=fill + (255,))
    if glow:
        g = img.copy().filter(ImageFilter.GaussianBlur(glow[0]))
        a = np.array(g)
        a[..., :3] = glow[1]
        a[..., 3] = (a[..., 3] * glow[2]).astype(np.uint8)
        g = Image.fromarray(a)
        g.alpha_composite(img)
        img = g
    return img


def fit_img(text, path, var, size, fill, maxw=940, minsize=40, **kw):
    """Tự thu nhỏ cỡ chữ cho dòng dài nhất vừa khung."""
    while size > minsize:
        f = font(path, size, var)
        if max(text_w(l, f, kw.get("tracking", 0)) for l in text.split("\n")) <= maxw:
            break
        size -= 4
    return text_img(text, font(path, size, var), fill, maxw=maxw + 200, **kw)


def emoji_img(name, size):
    p = ASSETS / "emoji" / f"{name}.png"
    img = Image.open(p).convert("RGBA")
    s = size / max(img.size)
    return img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)


def pill(text, f, fg, bg, padx=34, pady=16, outline=None):
    tw = int(f.getlength(text))
    asc, desc = f.getmetrics()
    w, h = tw + padx * 2, asc + desc + pady * 2
    img = Image.new("RGBA", (w + 4, h + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((2, 2, w + 1, h + 1), radius=h // 2, fill=bg, outline=outline, width=2)
    d.text((2 + padx, 2 + pady), text, font=f, fill=fg)
    return img


def card(w, h, r=36, fill=(255, 255, 255, 16), outline=(236, 200, 122, 90)):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle((1, 1, w - 2, h - 2), radius=r, fill=fill, outline=outline, width=2)
    return img


def gold_rule(w=140):
    img = Image.new("RGBA", (w, 10), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.line((0, 5, w, 5), fill=GOLD + (200,), width=2)
    d.regular_polygon((w / 2, 5, 5), 4, fill=GOLD + (255,))
    return img


KIND_COL = {"good": GREEN, "bad": RED, "neutral": GOLD}


# ------------------------------------------------------------------ nền
G = {}


def init_background(highlight=None, seed=7):
    rng = np.random.default_rng(seed)
    w, h = W + 240, H + 240
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    img = np.zeros((h, w, 3), np.float32)
    t = (yy / h)[..., None]
    img += np.array([10, 8, 30]) * (1 - t) + np.array([24, 10, 40]) * t
    for bx, by, r, col, k in [(0.25, 0.22, 520, (70, 40, 120), 0.9), (0.80, 0.35, 460, (30, 60, 120), 0.7),
                              (0.55, 0.62, 600, (110, 40, 90), 0.55), (0.15, 0.80, 480, (40, 50, 110), 0.6),
                              (0.85, 0.88, 420, (120, 70, 40), 0.35)]:
        d2 = ((xx - bx * w) ** 2 + (yy - by * h) ** 2) / (r * r)
        img += np.exp(-d2)[..., None] * np.array(col) * k
    noise = np.zeros((h, w), np.float32)
    for sc, amp in [(8, 1.0), (16, 0.5), (32, 0.25)]:
        cell = h // sc
        small = rng.random((h // cell + 1, w // cell + 1)).astype(np.float32)
        n = np.array(Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), np.float32) / 255
        noise += n * amp
    img *= (0.65 + 0.7 * noise / 1.75)[..., None]
    G["neb"] = np.clip(img, 0, 255).astype(np.float32)

    def stars(n):
        layer = np.zeros((H, W), np.float32)
        for x, y, b in zip(rng.integers(0, W, n), rng.integers(0, H, n), rng.random(n) ** 3):
            r = 1 + int(b * 2.5)
            x0, x1, y0, y1 = max(0, x - r * 2), min(W, x + r * 2 + 1), max(0, y - r * 2), min(H, y + r * 2 + 1)
            gy, gx = np.mgrid[y0:y1, x0:x1]
            g = np.exp(-((gx - x) ** 2 + (gy - y) ** 2) / (0.6 * r * r))
            layer[y0:y1, x0:x1] = np.maximum(layer[y0:y1, x0:x1], g * (90 + 165 * b))
        return layer

    G["stars"] = [stars(160) for _ in range(3)]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    G["vign"] = (1 - 0.55 * (((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.7)) ** 2)).clip(0.35, 1)[..., None]
    G["wheel"] = make_wheel(highlight)


def make_wheel(hl=None, S=1040):
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = S / 2
    for r, wdt, a in [(c - 6, 3, 220), (c - 70, 2, 160), (c - 190, 2, 140), (c - 205, 1, 90), (130, 2, 150)]:
        d.ellipse((c - r, c - r, c + r, c + r), outline=GOLD + (a,), width=wdt)
    fchi = font(LORA, 46, "SemiBold")
    fhan = font(CJK, 64)
    for i in range(12):
        ang = math.radians(i * 30 - 90)
        a2 = math.radians(i * 30 - 90 + 15)
        for r0, r1 in [(c - 70, c - 6), (130, c - 190)]:
            d.line((c + r0 * math.cos(a2), c + r0 * math.sin(a2), c + r1 * math.cos(a2), c + r1 * math.sin(a2)),
                   fill=GOLD + (110,), width=2)
        on = i == hl
        for txt, f, rr, size, col in [(CHI[i], fchi, c - 38, (220, 80), CREAM), (HAN[i], fhan, c - 130, (120, 110), MUTED)]:
            tile = Image.new("RGBA", size, (0, 0, 0, 0))
            tw = f.getlength(txt)
            ImageDraw.Draw(tile).text(((size[0] - tw) / 2, 6), txt, font=f,
                                      fill=(GOLD if on else col) + (255 if on else 170,))
            tile = tile.rotate(-(i * 30), resample=Image.BICUBIC, expand=True)
            px, py = c + rr * math.cos(ang), c + rr * math.sin(ang)
            img.alpha_composite(tile, (int(px - tile.width / 2), int(py - tile.height / 2)))
        if on:
            seg = Image.new("RGBA", (S, S), (0, 0, 0, 0))
            sd = ImageDraw.Draw(seg)
            sd.pieslice((6, 6, S - 6, S - 6), i * 30 - 105, i * 30 - 75, fill=GOLD + (40,))
            sd.ellipse((190, 190, S - 190, S - 190), fill=(0, 0, 0, 0))
            img.alpha_composite(seg)
    pts = [(c + (110 if k % 2 == 0 else 46) * math.cos(math.radians(k * 22.5 - 90)),
            c + (110 if k % 2 == 0 else 46) * math.sin(math.radians(k * 22.5 - 90))) for k in range(16)]
    d.polygon(pts, outline=GOLD + (170,), width=2)
    return img


def fade(img, a):
    if a >= 0.999:
        return img
    out = img.copy()
    out.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    return out


def background(t, wheel_a, wheel_scale):
    ox = int(120 + 110 * math.sin(t / 17))
    oy = int(120 + 110 * math.cos(t / 23))
    bg = G["neb"][oy:oy + H, ox:ox + W].copy()
    for k, s in enumerate(G["stars"]):
        f = 0.55 + 0.45 * math.sin(t * (1.3 + 0.7 * k) + k * 2.1)
        bg += (s * f)[..., None] * np.array([1.0, 0.96, 0.9], np.float32)
    bg *= G["vign"]
    img = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8)).convert("RGBA")
    w = G["wheel"].rotate(-t * 4.0, resample=Image.BICUBIC)
    if abs(wheel_scale - 1) > 1e-3:
        n = int(w.width * wheel_scale)
        w = w.resize((n, n), Image.BILINEAR)
    w = fade(w, wheel_a)
    img.alpha_composite(w, (int(540 - w.width / 2), int(900 - w.height / 2)))
    return img


# ------------------------------------------------------------------ phần tử động
class El:
    def __init__(self, img, cx, y, t0, rise=40, dur=0.7, pop=False):
        self.img, self.cx, self.y, self.t0, self.rise, self.dur, self.pop = img, cx, y, t0, rise, dur, pop

    def draw(self, base, t, L):
        t1 = L - 0.45
        if t < self.t0 or t > L:
            return
        a = ease((t - self.t0) / self.dur)
        if t > t1:
            a *= 1 - ease((t - t1) / 0.45)
        if a <= 0.01:
            return
        img = self.img
        dy = (1 - ease((t - self.t0) / self.dur)) * self.rise
        if self.pop:
            s = 0.6 + 0.4 * ease((t - self.t0) / 0.35)
            if s < 0.999:
                img = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.BILINEAR)
        x = int(self.cx - img.width / 2)
        y = int(self.y + dy - (img.height - self.img.height) / 2)
        base.alpha_composite(fade(img, a), (x, y))


def header_el(text):
    return El(fit_img(text, MONT, "SemiBold", 30, GOLD, maxw=900, minsize=22, tracking=4), 540, 150, 0.0, rise=0, dur=0.5)


# ------------------------------------------------------------------ các loại cảnh
def sc_intro(sc, script):
    glow = Image.new("RGBA", (900, 900), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((150, 150, 750, 750), fill=(255, 190, 110, 70))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    return [
        El(glow, 540, 450, 0.0, rise=0, dur=1.2),
        El(fit_img(sc["kicker"], MONT, "SemiBold", 44, GOLD, maxw=900, tracking=10), 540, 690, 0.4),
        El(fit_img(sc["title"], LORA, "Bold", 150, CREAM, maxw=920, glow=(18, (255, 200, 120), 0.6)), 540, 750, 0.7, rise=60),
        El(gold_rule(220), 540, 955, 1.2, rise=0),
        El(fit_img(sc["subtitle"], MONT, "Medium", 56, GOLD, maxw=900, tracking=6), 540, 975, 1.4),
        El(fit_img(sc.get("note", ""), LORA_I, "Italic", 44, MUTED, maxw=900), 540, 1085, 2.0),
    ]


def sc_cards(sc, script):
    els = [header_el(script["header"]),
           El(fit_img(sc["heading"], LORA, "Bold", 76, CREAM, lh=1.15), 540, 300, 0.2)]
    fbig, fsm, ftag = font(LORA, 66, "Bold"), font(MONT, 36, "Medium"), font(MONT, 32, "SemiBold")
    cards = sc["cards"][:3]
    ch = 300 if len(cards) <= 2 else 250
    gap = 40
    for i, c in enumerate(cards):
        im = card(880, ch)
        d = ImageDraw.Draw(im)
        d.text((56, 40), c["big"], font=fbig, fill=GOLD + (255,))
        d.text((56, ch - 150), c["line1"], font=fsm, fill=CREAM + (255,))
        d.text((56, ch - 100), c["line2"], font=fsm, fill=MUTED + (255,))
        col = KIND_COL.get(c.get("kind"), GOLD)
        p = pill(c["tag"], ftag, CREAM + (255,), col + (70,), outline=col + (200,))
        im.alpha_composite(p, (880 - p.width - 44, 50))
        els.append(El(im, 540, 600 + i * (ch + gap), 0.9 + i * 0.6, rise=60))
    y = 600 + len(cards) * (ch + gap) + 20
    if sc.get("footer"):
        els.append(El(text_img(sc["footer"], font(MONT, 36, "Regular"), MUTED, lh=1.45), 540, y, 2.4))
    return els


def sc_quote(sc, script):
    return [
        header_el(script["header"]),
        El(text_img(sc["label"], font(MONT, 40, "SemiBold"), GOLD, tracking=8), 540, 510, 0.2),
        El(gold_rule(160), 540, 600, 0.4, rise=0),
        El(fit_img(sc["quote"], LORA_I, "SemiBold Italic", 84, CREAM, maxw=920, lh=1.2,
                   glow=(14, (255, 200, 120), 0.35)), 540, 650, 0.6, rise=50),
        El(text_img(sc["body"], font(MONT, 42, "Regular"), CREAM, maxw=800, lh=1.5), 540, 950, 1.6),
    ]


def sc_aspect(sc, script):
    ring = Image.new("RGBA", (260, 260), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse((4, 4, 255, 255), fill=(255, 255, 255, 14), outline=GOLD + (170,), width=3)
    e = emoji_img(sc["emoji"], 130)
    ring.alpha_composite(e, ((260 - e.width) // 2, (260 - e.height) // 2))
    return [
        header_el(script["header"]),
        El(text_img(f"0{sc['index']}  /  0{sc['total']}", font(MONT, 34, "Medium"), MUTED, tracking=6), 540, 480, 0.1),
        El(ring, 540, 580, 0.2, pop=True, rise=0),
        El(fit_img(sc["title"], LORA, "Bold", 96, GOLD, tracking=4, glow=(16, (255, 190, 110), 0.4)), 540, 870, 0.45),
        El(text_img(sc["body"], font(MONT, 46, "Regular"), CREAM, maxw=860, lh=1.5), 540, 1040, 0.9),
    ]


def sc_ranking(sc, script):
    col = KIND_COL.get(sc.get("kind"), GOLD)
    els = [header_el(script["header"]),
           El(fit_img(sc["heading"], LORA, "Bold", 80, CREAM, glow=(16, col, 0.35)), 540, 330, 0.2)]
    fname, fnote = font(LORA, 56, "Bold"), font(MONT, 32, "Regular")
    items = sc["items"][:4]
    for i, it in enumerate(items):
        im = card(900, 190, r=40, outline=col + (110,))
        circ = Image.new("RGBA", (130, 130), (0, 0, 0, 0))
        ImageDraw.Draw(circ).ellipse((2, 2, 127, 127), fill=col + (40,), outline=col + (200,), width=3)
        e = emoji_img(it["emoji"], 82)
        circ.alpha_composite(e, ((130 - e.width) // 2, (130 - e.height) // 2))
        im.alpha_composite(circ, (26, 30))
        d = ImageDraw.Draw(im)
        note = wrap(it["note"], fnote, 670)[:2]
        top = 22 if len(note) > 1 else 34
        d.text((190, top), it["name"], font=fname, fill=GOLD + (255,))
        for k, line in enumerate(note):
            d.text((190, top + 76 + k * 40), line, font=fnote, fill=CREAM + (235,))
        els.append(El(im, 540, 560 + i * 215, 0.8 + i * 0.45, rise=50))
    return els


def sc_hours(sc, script):
    els = [header_el(script["header"]),
           El(fit_img(sc["heading"], LORA, "Bold", 84, CREAM, glow=(16, (255, 190, 110), 0.35)), 540, 330, 0.2)]
    fch, fr = font(LORA, 64, "Bold"), font(MONT, 36, "Medium")
    for i, h in enumerate(sc["hours"][:6]):
        im = card(420, 200, r=32)
        d = ImageDraw.Draw(im)
        t1 = f"Giờ {h['chi']}"
        d.text(((420 - fch.getlength(t1)) / 2, 34), t1, font=fch, fill=GOLD + (255,))
        d.text(((420 - fr.getlength(h["range"])) / 2, 122), h["range"], font=fr, fill=CREAM + (235,))
        r, c = divmod(i, 2)
        els.append(El(im, 540 + (c * 2 - 1) * 225, 560 + r * 230, 0.8 + i * 0.25, rise=40))
    if sc.get("note"):
        els.append(El(text_img(sc["note"], font(LORA_I, 40, "Italic"), MUTED, maxw=860), 540, 1270, 2.5))
    return els


def sc_calendar(sc, script):
    els = [header_el(script["header"]),
           El(fit_img(sc["heading"], LORA, "Bold", 70, CREAM, lh=1.15), 540, 280, 0.2)]
    year, month = sc["year"], sc["month"]
    good = {int(k): v for k, v in sc["good"].items()}
    bad = {int(k): v for k, v in sc["bad"].items()}
    cw, chh = 120, 112
    start = calendar.monthrange(year, month)[0]  # 0 = Thứ Hai
    ndays = calendar.monthrange(year, month)[1]
    rows = (start + ndays + 6) // 7
    grid = Image.new("RGBA", (cw * 7 + 40, chh * rows + 90), (0, 0, 0, 0))
    d = ImageDraw.Draw(grid)
    fh, fd = font(MONT, 30, "SemiBold"), font(MONT, 40, "Medium")
    for k, n in enumerate(["T2", "T3", "T4", "T5", "T6", "T7", "CN"]):
        d.text((20 + k * cw + (cw - fh.getlength(n)) / 2, 10), n, font=fh, fill=(GOLD if n == "CN" else MUTED) + (255,))
    pos = {}
    for day in range(1, ndays + 1):
        r, c = divmod(start + day - 1, 7)
        cx, cy = 20 + c * cw + cw / 2, 80 + r * chh + chh / 2
        pos[day] = (cx, cy)
        d.text((cx - fd.getlength(str(day)) / 2, cy - 26), str(day), font=fd, fill=CREAM + (230,))
    gy = 520
    els.append(El(grid, 540, gy, 0.6, rise=40))
    gx0 = 540 - grid.width / 2
    for j, day in enumerate(sorted(list(good) + list(bad))):
        col = GOLD if day in good else RED
        ring = Image.new("RGBA", (104, 104), (0, 0, 0, 0))
        rd = ImageDraw.Draw(ring)
        rd.ellipse((4, 4, 99, 99), fill=col + (60,), outline=col + (255,), width=4)
        rd.text((52 - fd.getlength(str(day)) / 2, 26), str(day), font=fd, fill=(255, 255, 255, 255))
        cx, cy = pos[day]
        els.append(El(ring, gx0 + cx, gy + cy - 52, 1.4 + j * 0.1, rise=0, pop=True, dur=0.3))
    fl = font(MONT, 36, "Medium")
    leg = Image.new("RGBA", (900, 170), (0, 0, 0, 0))
    ld = ImageDraw.Draw(leg)
    ld.ellipse((40, 22, 76, 58), fill=GOLD + (255,))
    ld.text((98, 14), sc["legend_good"], font=fl, fill=CREAM + (255,))
    ld.ellipse((40, 104, 76, 140), fill=RED + (255,))
    ld.text((98, 96), sc["legend_bad"], font=fl, fill=CREAM + (255,))
    els.append(El(leg, 540, gy + grid.height + 30, 3.2))
    return els


def sc_luck(sc, script):
    els = [header_el(script["header"]),
           El(text_img("MÀU SẮC HỢP", font(MONT, 40, "SemiBold"), GOLD, tracking=8), 540, 360, 0.2)]
    fl = font(MONT, 34, "Medium")
    cols = sc["colors"][:4]
    n = len(cols)
    for k, c in enumerate(cols):
        sw = Image.new("RGBA", (220, 250), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sw)
        sd.ellipse((40, 10, 180, 150), fill=tuple(c["rgb"]) + (255,), outline=(255, 255, 255, 120), width=3)
        sd.text(((220 - fl.getlength(c["name"])) / 2, 175), c["name"], font=fl, fill=CREAM + (255,))
        els.append(El(sw, 540 + (k - (n - 1) / 2) * 235, 460, 0.5 + k * 0.15, pop=True, rise=0, dur=0.4))
    els += [
        El(text_img(sc["element_note"], font(LORA_I, 40, "Italic"), MUTED), 540, 740, 1.3),
        El(gold_rule(160), 540, 880, 1.6, rise=0),
        El(text_img("HƯỚNG TỐT", font(MONT, 40, "SemiBold"), GOLD, tracking=8), 540, 930, 1.8),
        El(fit_img(sc["direction"], LORA, "Bold", 92, CREAM, glow=(14, (255, 190, 110), 0.35)), 540, 1000, 2.0),
        El(text_img(sc["avoid"], font(MONT, 38, "Regular"), MUTED), 540, 1190, 2.6),
    ]
    return els


def sc_outro(sc, script, channel=""):
    els = [
        El(text_img(sc["kicker"], font(MONT, 40, "SemiBold"), GOLD, tracking=8), 540, 330, 0.2),
        El(fit_img(sc["title"], LORA, "Bold", 120, CREAM, glow=(20, (255, 200, 120), 0.5)), 540, 400, 0.5, rise=60),
        El(text_img(sc["body"], font(LORA_I, 52, "Italic"), GOLD, lh=1.4, maxw=900), 540, 590, 1.2),
        El(text_img(sc["disclaimer"], font(MONT, 30, "Regular"), MUTED), 540, 1390, 3.0),
    ]
    if sc.get("cta"):
        els.append(El(pill(sc["cta"], font(MONT, 34, "SemiBold"), (30, 18, 40, 255), GOLD + (255,), padx=40, pady=22),
                      540, 1260, 2.4, pop=True, rise=0, dur=0.4))
    if channel:
        els.append(El(text_img(channel, font(MONT, 34, "SemiBold"), CREAM, tracking=3), 540, 1160, 2.8))
    return els


BUILDERS = {"intro": sc_intro, "cards": sc_cards, "quote": sc_quote, "aspect": sc_aspect, "ranking": sc_ranking,
            "hours": sc_hours, "calendar": sc_calendar, "luck": sc_luck, "outro": sc_outro}


# ------------------------------------------------------------------ render
def wheel_params(gt, total, intro_len, outro_start):
    if gt < intro_len:
        return 0.75, 1.0
    k = ease((gt - intro_len) / 1.2)
    a = 0.75 - (0.75 - 0.16) * k
    if gt > outro_start:
        a = 0.16 + 0.14 * ease((gt - outro_start) / 1.5)
    return a, 1.0 + 0.12 * ease((gt - intro_len) / 1.5)


def build_elements(script, i, channel=""):
    sc = script["scenes"][i]
    if sc["type"] == "outro":
        return sc_outro(sc, script, channel)
    return BUILDERS[sc["type"]](sc, script)


def frame(script, i, lt, starts, lengths, els):
    total = sum(lengths)
    gt = starts[i] + lt
    wa, ws = wheel_params(gt, total, lengths[0], starts[-1])
    img = background(gt, wa, ws)
    for e in els:
        e.draw(img, lt, lengths[i])
    return img.convert("RGB")


def _worker_init(highlight):
    init_background(highlight)


def render_scene(args):
    script, i, starts, lengths, out, fps, channel = args
    els = build_elements(script, i, channel)
    n = int(round(lengths[i] * fps))
    tmp = out[:-4] + ".tmp.mp4"
    p = subprocess.Popen([ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(fps), tmp], stdin=subprocess.PIPE)
    for f in range(n):
        p.stdin.write(frame(script, i, f / fps, starts, lengths, els).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError(f"ffmpeg lỗi ở cảnh {i}")
    os.replace(tmp, out)
    return out


def render_all(script, lengths, work_dir, fps=30, workers=None, channel=""):
    import multiprocessing as mp
    starts = [sum(lengths[:k]) for k in range(len(lengths))]
    jobs = [(script, i, starts, lengths, str(Path(work_dir) / f"scene_{i:02d}.mp4"), fps, channel)
            for i in range(len(lengths))]
    workers = workers or max(1, (os.cpu_count() or 2) - 1)
    if workers == 1:
        _worker_init(script.get("highlight"))
        return [render_scene(j) for j in jobs]
    ctx = mp.get_context("spawn")
    with ctx.Pool(workers, initializer=_worker_init, initargs=(script.get("highlight"),)) as pool:
        return pool.map(render_scene, jobs)
