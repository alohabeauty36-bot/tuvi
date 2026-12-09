"""Kiểu video "Thầy tử vi": nhân vật hoạt hình nhép miệng theo giọng đọc + khung phụ đề + thanh tiến trình."""
import math
import os
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .render import CREAM, GOLD, LORA, MONT, MUTED, ffmpeg_exe, font, text_w, wrap

W, H = 1080, 1920
SS = 2  # vẽ to gấp đôi rồi thu nhỏ cho mịn

BG_TOP, BG_BOT = (44, 20, 34), (20, 12, 22)
SKIN, SKIN_D = (234, 186, 140), (200, 140, 100)
HAIR, HAIR_D = (240, 232, 214), (205, 194, 172)
ROBE, ROBE_D = (118, 36, 48), (84, 24, 36)
HAT, HAT_D = (40, 34, 52), (28, 22, 38)
LINE = (92, 52, 40)
GOLDL = (214, 168, 92)

HEAD_CX, HEAD_CY = 540, 735
MOUTH_C = (540, 886)
EYE_L, EYE_R = (466, 748), (614, 748)


def _ss(v):
    return [int(x * SS) for x in v]


def _layer():
    img = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    return img, ImageDraw.Draw(img)


def _down(img):
    return img.resize((img.width // SS, img.height // SS), Image.LANCZOS)


# ------------------------------------------------------------------ nền + khung + tiêu đề
def make_background(head, seed=11):
    rng = np.random.default_rng(seed)
    yy = np.linspace(0, 1, H)[:, None, None]
    arr = np.array(BG_TOP) * (1 - yy) + np.array(BG_BOT) * yy
    arr = np.repeat(arr, W, axis=1)
    xx = np.linspace(-1, 1, W)[None, :, None]
    yy2 = np.linspace(-1, 1, H)[:, None, None]
    glow = np.exp(-((xx) ** 2 / 0.35 + (yy2 + 0.22) ** 2 / 0.12))
    arr += glow * np.array([60, 26, 40])
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(img)
    for _ in range(140):
        x, y = rng.integers(40, W - 40), rng.integers(40, H - 40)
        r = rng.choice([1, 1, 2, 2, 3])
        a = int(rng.integers(60, 200))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(230, 190, 120, a))
    d.rounded_rectangle((26, 26, W - 27, H - 27), radius=46, outline=GOLD + (150,), width=3)
    d.rounded_rectangle((44, 44, W - 45, H - 45), radius=36, outline=GOLD + (60,), width=2)

    def center(txt, f, y, fill, tracking=0):
        x = (W - text_w(txt, f, tracking)) / 2
        if tracking:
            for ch in txt:
                d.text((x, y), ch, font=f, fill=fill)
                x += f.getlength(ch) + tracking
        else:
            d.text((x, y), txt, font=f, fill=fill)

    fk = font(MONT, 40, "SemiBold")
    center(head["kicker"], fk, 78, GOLD, 2)
    kw = text_w(head["kicker"], fk, 2)
    for sx in (W / 2 - kw / 2 - 36, W / 2 + kw / 2 + 36):
        d.polygon([(sx, 88), (sx + 6, 102), (sx + 18, 106), (sx + 6, 110), (sx, 124), (sx - 6, 110), (sx - 18, 106),
                   (sx - 6, 102)], fill=GOLD + (255,))
    size = 132
    while size > 70 and font(LORA, size, "Bold").getlength(head["title"]) > 900:
        size -= 6
    ft = font(LORA, size, "Bold")
    title = Image.new("RGBA", (W, 220), (0, 0, 0, 0))
    td = ImageDraw.Draw(title)
    td.text(((W - ft.getlength(head["title"])) / 2, 30), head["title"], font=ft, fill=CREAM + (255,))
    g = title.filter(ImageFilter.GaussianBlur(14))
    ga = np.array(g)
    ga[..., :3] = (255, 200, 120)
    ga[..., 3] = (ga[..., 3] * 0.45).astype(np.uint8)
    img.alpha_composite(Image.fromarray(ga), (0, 110))
    img.alpha_composite(title, (0, 110))
    center(head["sub"], font(MONT, 54, "Bold"), 282, GOLD, 3)
    d.line((190, 372, W - 190, 372), fill=GOLD + (120,), width=2)
    return img


def make_halo(R=350):
    S = R * 2 + 20
    img = Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = S * SS / 2
    for r, a, w in [(R, 140, 3), (R - 34, 70, 2), (R - 110, 50, 2)]:
        r *= SS
        d.ellipse((c - r, c - r, c + r, c + r), outline=GOLD + (a,), width=w * SS)
    for k in range(72):
        ang = math.radians(k * 5)
        r0 = (R - 34) * SS
        r1 = (R - (10 if k % 6 == 0 else 22)) * SS
        d.line((c + r0 * math.cos(ang), c + r0 * math.sin(ang), c + r1 * math.cos(ang), c + r1 * math.sin(ang)),
               fill=GOLD + (120 if k % 6 == 0 else 60,), width=2 * SS)
    for k in range(12):
        ang = math.radians(k * 30 + 15)
        r = (R - 72) * SS
        x, y = c + r * math.cos(ang), c + r * math.sin(ang)
        d.regular_polygon((x, y, 9 * SS), 4, rotation=45, fill=GOLD + (110,))
    return _down(img)


# ------------------------------------------------------------------ nhân vật
HB = (280, 380, 800, 1175)          # vùng đầu (mũ -> chót râu)
PIVOT = (540, 1010)                 # cổ: tâm xoay đầu
BROWS = {
    "neutral": ([(418, 702), (463, 690), (508, 698)], [(572, 698), (617, 690), (662, 702)]),
    "good": ([(418, 692), (463, 672), (508, 686)], [(572, 686), (617, 672), (662, 692)]),
    "bad": ([(418, 708), (463, 694), (508, 678)], [(572, 678), (617, 694), (662, 708)]),
}


def make_character():
    def painter():
        img, d = _layer()

        def P(pts):
            return [(x * SS, y * SS) for x, y in pts]

        def E(box, **kw):
            d.ellipse(_ss(box), **kw)

        def RR(box, r, **kw):
            d.rounded_rectangle(_ss(box), radius=r * SS, **kw)
        return img, d, P, E, RR

    ow = 4 * SS
    # ---- thân, tay, quả cầu, bàn
    img, d, P, E, RR = painter()
    RR((190, 1060, 890, 1460), 150, fill=ROBE, outline=GOLDL, width=ow)
    d.polygon(P([(300, 1100), (390, 1060), (420, 1400), (330, 1400)]), fill=ROBE_D)
    d.polygon(P([(780, 1100), (690, 1060), (660, 1400), (750, 1400)]), fill=ROBE_D)
    d.polygon(P([(400, 1040), (540, 1240), (680, 1040), (640, 1030), (540, 1180), (440, 1030)]), fill=GOLDL)
    d.polygon(P([(440, 1030), (540, 1180), (640, 1030)]), fill=(36, 20, 30))
    for cx in (300, 780):
        for k in range(3):
            E((cx - 16, 1180 + k * 60 - 16, cx + 16, 1180 + k * 60 + 16), outline=GOLDL + (160,), width=3 * SS)
    RR((240, 1300, 440, 1380), 40, fill=SKIN, outline=SKIN_D, width=3 * SS)
    RR((640, 1300, 840, 1380), 40, fill=SKIN, outline=SKIN_D, width=3 * SS)
    E((450, 1220, 630, 1400), fill=(110, 80, 160), outline=GOLDL, width=ow)
    E((470, 1240, 610, 1380), fill=(130, 98, 186))
    RR((470, 1385, 610, 1420), 12, fill=GOLDL)
    RR((120, 1405, 960, 1478), 24, fill=(62, 34, 46), outline=GOLDL, width=ow)
    body = _down(img)
    # ánh phản chiếu trên quả cầu (vẽ sau biểu tượng)
    img, d, P, E, RR = painter()
    E((490, 1250, 545, 1290), fill=(230, 220, 255, 170))
    ball_shine = _down(img).crop((440, 1210, 640, 1410))

    # ---- đầu (chưa có lông mày, mắt, miệng, ria)
    img, d, P, E, RR = painter()
    E((322, 720, 392, 820), fill=SKIN_D)
    E((688, 720, 758, 820), fill=SKIN_D)
    E((360, 560, 720, 960), fill=SKIN)
    E((372, 580, 700, 940), fill=(240, 196, 152))
    for cx in (420, 660):
        E((cx - 34, 800, cx + 34, 836), fill=(240, 168, 140))
    d.polygon(P([(362, 640), (400, 640), (380, 760), (352, 730)]), fill=HAIR)
    d.polygon(P([(718, 640), (680, 640), (700, 760), (728, 730)]), fill=HAIR)
    d.line(P([(548, 760), (528, 828), (552, 834)]), fill=LINE, width=5 * SS, joint="curve")
    beard = [(368, 840), (400, 900), (450, 930), (540, 940), (630, 930), (680, 900), (712, 840), (722, 900), (700, 980),
             (650, 1050), (600, 1110), (540, 1150), (480, 1110), (430, 1050), (380, 980), (358, 900)]
    d.polygon(P(beard), fill=HAIR, outline=HAIR_D)
    for k, x in enumerate(range(440, 650, 30)):
        d.line(P([(x, 960 + (k % 2) * 10), (540 + (x - 540) * 0.6, 1110 - abs(x - 540) * 0.3)]), fill=HAIR_D, width=3 * SS)
    d.polygon(P([(410, 430), (670, 430), (700, 540), (380, 540)]), fill=HAT)
    d.line(P([(410, 430), (670, 430), (700, 540), (380, 540), (410, 430)]), fill=GOLDL, width=ow)
    RR((350, 520, 730, 620), 28, fill=HAT_D, outline=GOLDL, width=ow)
    RR((332, 600, 748, 652), 26, fill=(56, 42, 60), outline=GOLDL, width=ow)
    E((514, 544, 566, 596), fill=(186, 50, 56), outline=GOLDL, width=5 * SS)
    E((530, 560, 550, 580), fill=(244, 206, 150))
    head = _down(img).crop(HB)

    def part(drawfn, box):
        img, d, P, E, RR = painter()
        drawfn(d, P)
        return _down(img).crop(box), (box[0] - HB[0], box[1] - HB[1])

    brows = {}
    for tone, (lb, rb) in BROWS.items():
        brows[tone] = part(lambda d, P, lb=lb, rb=rb: (d.line(P(lb), fill=HAIR, width=14 * SS, joint="curve"),
                                                       d.line(P(rb), fill=HAIR, width=14 * SS, joint="curve")),
                           (400, 650, 680, 730))

    def eyes_open(d, P):
        for cx, cy in (EYE_L, EYE_R):
            d.ellipse(_ss((cx - 38, cy - 24, cx + 38, cy + 24)), fill=(252, 248, 240), outline=LINE, width=3 * SS)
            d.ellipse(_ss((cx - 15, cy - 16, cx + 15, cy + 14)), fill=(34, 24, 26))
            d.ellipse(_ss((cx - 6, cy - 10, cx + 3, cy - 1)), fill=(255, 255, 255))

    def eyes_closed(d, P):
        for cx, cy in (EYE_L, EYE_R):
            d.arc(_ss((cx - 34, cy - 14, cx + 34, cy + 14)), 10, 170, fill=LINE, width=5 * SS)

    eyes = {"open": part(eyes_open, (400, 700, 690, 800)), "closed": part(eyes_closed, (400, 700, 690, 800))}

    mx, my = MOUTH_C
    MC = (110, 36, 40)

    def mouth(level, tone="neutral"):
        def f(d, P):
            if level == 0:
                if tone == "good":
                    d.arc(_ss((mx - 26, my - 30, mx + 26, my + 6)), 25, 155, fill=(110, 48, 40), width=6 * SS)
                elif tone == "bad":
                    d.arc(_ss((mx - 22, my - 6, mx + 22, my + 20)), 205, 335, fill=(110, 48, 40), width=6 * SS)
                else:
                    d.line(_ss((mx - 22, my - 6, mx, my - 2, mx + 22, my - 6)), fill=(110, 48, 40), width=5 * SS)
            else:
                h = [0, 10, 20, 30][level]
                w = [0, 22, 28, 32][level]
                d.ellipse(_ss((mx - w, my - 12, mx + w, my - 12 + h * 1.6)), fill=MC)
                if level >= 2:
                    d.ellipse(_ss((mx - w * 0.55, my - 12 + h * 0.9, mx + w * 0.55, my - 12 + h * 1.55)),
                              fill=(222, 120, 120))
        return f

    box = (470, 840, 610, 940)
    mouths = {tone: [part(mouth(0, tone), box)] + [part(mouth(k), box) for k in (1, 2, 3)]
              for tone in ("neutral", "good", "bad")}

    def must(d, P):
        for sgn in (-1, 1):
            pts = [(540, 834), (540 + sgn * 40, 826), (540 + sgn * 88, 840), (540 + sgn * 120, 868),
                   (540 + sgn * 70, 860), (540 + sgn * 25, 856), (540, 860)]
            d.polygon(P(pts), fill=HAIR, outline=HAIR_D)

    mustache = part(must, (400, 810, 680, 880))

    glow = Image.new("RGBA", (420, 420), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((70, 70, 350, 350), fill=(200, 160, 255, 170))
    glow = glow.filter(ImageFilter.GaussianBlur(46))
    return {"body": body, "head": head, "brows": brows, "eyes": eyes, "mouths": mouths, "mustache": mustache,
            "glow": glow, "shine": ball_shine}


def head_image(ch, tone, level, blink):
    img = ch["head"].copy()
    for im, pos in (ch["brows"][tone], ch["eyes"]["closed" if blink else "open"], ch["mouths"][tone][level],
                    ch["mustache"]):
        img.alpha_composite(im, pos)
    return img


# ------------------------------------------------------------------ phụ đề karaoke
CARD_Y, CARD_H = 1498, 300
CARD_W = 948
HILITE = (255, 212, 84)
KW_COLORS = {"good": (130, 222, 150), "bad": (245, 118, 100), "gold": GOLD}
GOOD_PHRASES = ["may mắn", "gặp may", "ngày đẹp", "tin vui", "khởi sắc", "quý nhân", "tài lộc", "dồi dào", "hanh thông",
                "thuận lợi", "vận đang lên", "tốt", "đẹp", "hợp", "thuận", "vui"]
BAD_PHRASES = ["cẩn trọng", "cẩn thận", "ngày xấu", "chậm lại", "hạn chế", "nóng nảy", "mệt mỏi", "xung", "hại",
               "tránh", "xấu"]
_PUNCT = ".,!?:;“”\"'()"


def _norm(tok):
    return tok.strip(_PUNCT).lower()


def keyword_classes(tokens):
    from .knowledge import CHI
    low = [_norm(t) for t in tokens]
    cls = [None] * len(tokens)
    chis = {c.lower() for c in CHI}
    for i, w in enumerate(low):
        if any(ch.isdigit() for ch in w) or w in chis:
            cls[i] = "gold"
    for kind, phrases in (("bad", BAD_PHRASES), ("good", GOOD_PHRASES)):
        for ph in phrases:
            pw = ph.split()
            for i in range(len(low) - len(pw) + 1):
                if low[i:i + len(pw)] == pw and all(c is None for c in cls[i:i + len(pw)]):
                    for k in range(len(pw)):
                        cls[i + k] = kind
    return cls


_card_cache = {}


def karaoke_card(label, text, cur_word, label_col=GOLD):
    key = (label, text, cur_word)
    if key in _card_cache:
        return _card_cache[key]
    if len(_card_cache) > 6:
        _card_cache.clear()
    tokens = text.split()
    cls = keyword_classes(tokens)
    fl = font(MONT, 36, "Bold")
    size = 48
    while True:
        ft = font(MONT, size, "Bold")
        lines, line = [], []
        for i, tok in enumerate(tokens):
            test = " ".join(tokens[j] for j in line + [i])
            if line and ft.getlength(test) > 850:
                lines.append(line)
                line = [i]
            else:
                line.append(i)
        if line:
            lines.append(line)
        if len(lines) <= 3 or size <= 34:
            break
        size -= 2
    lh = int(size * 1.28)
    h = max(230, 90 + lh * len(lines) + 26)
    img = Image.new("RGBA", (CARD_W, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((1, 1, CARD_W - 2, h - 2), radius=30, fill=(30, 22, 34, 238), outline=GOLD + (170,), width=3)
    d.text(((CARD_W - fl.getlength(label)) / 2, 18), label, font=fl, fill=label_col + (255,))
    d.line((80, 72, CARD_W - 80, 72), fill=GOLD + (80,), width=2)
    top = 84 + (h - 84 - 16 - lh * len(lines)) / 2
    sp = ft.getlength(" ")
    for li, line in enumerate(lines):
        lw = ft.getlength(" ".join(tokens[j] for j in line))
        x = (CARD_W - lw) / 2
        y = top + li * lh
        for j in line:
            tok = tokens[j]
            if j == cur_word:
                col = HILITE + (255,)
                wb = ft.getlength(tok)
                d.rounded_rectangle((x - 6, y + 2, x + wb + 6, y + size * 1.18), radius=10, fill=(255, 212, 84, 46))
            elif j < cur_word:
                col = (KW_COLORS[cls[j]] if cls[j] else CREAM) + (255,)
            else:
                col = (KW_COLORS[cls[j]] if cls[j] else CREAM) + (125,)
            d.text((x, y), tok, font=ft, fill=col)
            x += ft.getlength(tok) + sp
    _card_cache[key] = img
    return img


def current_word(text, progress):
    tokens = text.split()
    lens = [len(t) + 1 for t in tokens]
    tot = sum(lens)
    target = progress * tot
    acc = 0
    for i, n in enumerate(lens):
        acc += n
        if acc >= target:
            return i
    return len(tokens) - 1


# ------------------------------------------------------------------ chữ to mở đầu
def make_overlay(text):
    lines = text.split("\n")
    size = 108
    while size > 60 and max(font(LORA, size, "Bold").getlength(l) for l in lines) > 860:
        size -= 4
    f = font(LORA, size, "Bold")
    lh = int(size * 1.12)
    w = int(max(f.getlength(l) for l in lines)) + 110
    h = lh * len(lines) + 80
    img = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((30, 30, 30 + w, 30 + h), radius=36, fill=(26, 10, 22, 228), outline=GOLD + (230,), width=5)
    txt = Image.new("RGBA", img.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(txt)
    for i, l in enumerate(lines):
        col = CREAM if i < len(lines) - 1 else HILITE
        td.text((30 + (w - f.getlength(l)) / 2, 30 + 34 + i * lh), l, font=f, fill=col + (255,))
    g = txt.filter(ImageFilter.GaussianBlur(12))
    ga = np.array(g)
    ga[..., :3] = (255, 190, 90)
    ga[..., 3] = (ga[..., 3] * 0.55).astype(np.uint8)
    img.alpha_composite(Image.fromarray(ga))
    img.alpha_composite(txt)
    return img


# ------------------------------------------------------------------ thẻ kêu gọi cuối video
CTA_W, CTA_H = 900, 300
CTA_CY = 1250
FOLLOW_RED = (236, 52, 78)


def _heart(d, cx, cy, r, fill):
    d.ellipse((cx - r, cy - r * 0.9, cx, cy + r * 0.1), fill=fill)
    d.ellipse((cx, cy - r * 0.9, cx + r, cy + r * 0.1), fill=fill)
    d.polygon([(cx - r * 0.97, cy - r * 0.25), (cx + r * 0.97, cy - r * 0.25), (cx, cy + r * 0.95)], fill=fill)


def _bubble(d, cx, cy, r, fill, dots):
    d.rounded_rectangle((cx - r, cy - r * 0.78, cx + r, cy + r * 0.55), radius=r * 0.5, fill=fill)
    d.polygon([(cx - r * 0.45, cy + r * 0.4), (cx - r * 0.7, cy + r * 0.95), (cx - r * 0.05, cy + r * 0.5)], fill=fill)
    for k in (-1, 0, 1):
        x = cx + k * r * 0.42
        d.ellipse((x - r * 0.12, cy - r * 0.23, x + r * 0.12, cy + r * 0.01), fill=dots)


def _share(d, cx, cy, r, fill):
    d.polygon([(cx + r, cy - r * 0.1), (cx + r * 0.05, cy - r * 0.85), (cx + r * 0.05, cy - r * 0.42),
               (cx - r * 0.95, cy - r * 0.3), (cx - r * 0.75, cy + r * 0.75), (cx - r * 0.35, cy + r * 0.05),
               (cx + r * 0.05, cy + r * 0.05), (cx + r * 0.05, cy + r * 0.62)], fill=fill)


def make_cta_panel(handle, name_w=300):
    S = 2
    img = Image.new("RGBA", (CTA_W * S, CTA_H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((2, 2, CTA_W * S - 3, CTA_H * S - 3), radius=40 * S, fill=(30, 14, 26, 240),
                        outline=GOLD + (230,), width=4 * S)
    # ảnh đại diện: vòng tròn vàng có chữ "Thầy"
    ax, ay, ar = 104 * S, 92 * S, 56 * S
    d.ellipse((ax - ar, ay - ar, ax + ar, ay + ar), fill=(118, 36, 48), outline=GOLD, width=4 * S)
    fa = font(LORA, 34 * S, "Bold")
    d.text((ax - fa.getlength("Thầy") / 2, ay - 26 * S), "Thầy", font=fa, fill=CREAM)
    name = handle or "Kênh tử vi của thầy"
    size = 40
    fn = font(MONT, size * S, "Bold")
    while fn.getlength(name) > name_w * S and size > 24:
        size -= 2
        fn = font(MONT, size * S, "Bold")
    while fn.getlength(name) > name_w * S and len(name) > 4:
        name = name[:-2].rstrip() + "…"
    d.text((182 * S, 52 * S), name, font=fn, fill=CREAM)
    fs = font(MONT, 28 * S, "Regular")
    d.text((182 * S, 104 * S), "Tử vi 12 con giáp", font=fs, fill=MUTED)
    d.line((48 * S, 172 * S, (CTA_W - 48) * S, 172 * S), fill=GOLD + (90,), width=2 * S)
    fi = font(MONT, 30 * S, "SemiBold")
    items = [("tim", "Thả tim"), ("bl", "Bình luận"), ("cs", "Chia sẻ")]
    for i, (k, lab) in enumerate(items):
        cx = (CTA_W * S) * (i * 2 + 1) / 6
        iw = 42 * S + 14 * S + fi.getlength(lab)
        x0 = cx - iw / 2
        icx, icy = x0 + 21 * S, 236 * S
        if k == "tim":
            _heart(d, icx, icy, 22 * S, FOLLOW_RED)
        elif k == "bl":
            _bubble(d, icx, icy, 22 * S, CREAM, (30, 14, 26))
        else:
            _share(d, icx, icy, 22 * S, GOLD)
        d.text((x0 + 56 * S, icy - 20 * S), lab, font=fi, fill=CREAM)
    return img.resize((CTA_W, CTA_H), Image.LANCZOS)


def make_cta_button(text, done=False):
    """Nút đỏ "+ THEO DÕI"; sau khi "chạm" đổi thành nút tối "✓ ĐÃ THEO DÕI" (dấu tích vẽ tay vì font không có)."""
    S = 2
    f = font(MONT, 34 * S, "Bold")
    label = ("ĐÃ " + text) if done else ("+ " + text)
    mark = 40 * S if done else 0
    w = int(max(240 * S, f.getlength("ĐÃ " + text) + 40 * S + 56 * S))
    h = 80 * S
    img = Image.new("RGBA", (w + 4, h + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if done:
        d.rounded_rectangle((2, 2, w, h), radius=22 * S, fill=(70, 52, 62), outline=GOLD + (200,), width=3 * S)
        col = GOLD
    else:
        d.rounded_rectangle((2, 2, w, h), radius=22 * S, fill=FOLLOW_RED)
        col = (255, 255, 255)
    bb = d.textbbox((0, 0), label, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    x = (w - tw - mark) / 2 - bb[0] + 2 + mark
    y = (h - th) / 2 - bb[1] + 2
    d.text((x, y), label, font=f, fill=col)
    if done:
        cx, cy = x + bb[0] - mark + 4 * S, y + bb[1] + th / 2
        d.line([(cx, cy), (cx + 8 * S, cy + 9 * S), (cx + 24 * S, cy - 11 * S)], fill=col, width=5 * S, joint="curve")
    return img.resize((img.width // S, img.height // S), Image.LANCZOS)


def draw_cta(img, bt, t):
    """Thẻ theo dõi bật lên ở đoạn cuối, nút đỏ nhấp nháy rồi chuyển thành "Đã theo dõi"."""
    c = R.get("cta")
    if not c:
        return
    xo = t - bt["t0"]
    if xo < 0:
        return
    s = back_ease(xo / 0.4)
    a = min(1.0, xo / 0.18)
    panel = c["panel"].copy()
    tap = bt["ss"] + 0.55 * max(0.5, bt["t1"] - bt["ss"])
    done = t >= tap
    btn = c["done"] if done else c["follow"]
    bx, by = CTA_W - 40 - btn.width, 52
    if not done:
        p = 1 + 0.045 * math.sin(max(0.0, xo - 0.4) * 2 * math.pi * 1.4)
        b2 = btn.resize((int(btn.width * p), int(btn.height * p)), Image.BILINEAR)
        panel.alpha_composite(b2, (int(bx - (b2.width - btn.width) / 2), int(by - (b2.height - btn.height) / 2)))
    else:
        k = t - tap
        p = 1 + 0.12 * math.exp(-k / 0.12) * math.sin(k * 30) if k < 0.6 else 1.0
        b2 = btn.resize((max(1, int(btn.width * p)), max(1, int(btn.height * p))), Image.BILINEAR)
        panel.alpha_composite(b2, (int(bx - (b2.width - btn.width) / 2), int(by - (b2.height - btn.height) / 2)))
        if k < 0.7:  # gợn sóng ở chỗ "chạm"
            lay = Image.new("RGBA", panel.size, (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            cx, cy = bx + btn.width / 2, by + btn.height / 2
            r = 30 + 170 * (k / 0.7)
            ld.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, int(200 * (1 - k / 0.7))), width=6)
            panel.alpha_composite(lay)
    if s < 0.995:
        panel = panel.resize((max(1, int(CTA_W * s)), max(1, int(CTA_H * s))), Image.BILINEAR)
    img.alpha_composite(fade(panel, a), (int(540 - panel.width / 2), int(CTA_CY - panel.height / 2)))


# ------------------------------------------------------------------ dựng khung hình
R = {}


def init(plan):
    R.update(plan)
    R["bg"] = make_background(plan["head"])
    d = ImageDraw.Draw(R["bg"])
    f = font(MONT, 30, "Regular")
    t = "Tử vi mang tính tham khảo • giải trí"
    d.text(((W - f.getlength(t)) / 2, 1814), t, font=f, fill=MUTED + (220,))
    R["halo"] = make_halo()
    R["char"] = make_character()
    R["overlays"] = {i: make_overlay(b["overlay"]) for i, b in enumerate(plan["beats"]) if b.get("overlay")}
    R["icons"] = {}
    R["page_starts"] = [p["t0"] for p in plan["pages"]]
    R["beat_starts"] = [b["t0"] for b in plan["beats"]]
    cta = next((b["cta"] for b in plan["beats"] if b.get("cta")), None)
    R["cta"] = None
    if cta:
        btn = cta.get("button") or "THEO DÕI"
        follow, done = make_cta_button(btn), make_cta_button(btn, done=True)
        R["cta"] = {"panel": make_cta_panel(cta.get("handle", ""), name_w=CTA_W - 40 - done.width - 182 - 24),
                    "follow": follow, "done": done}


def calendar_icon(top, big, size=112):
    S = 4
    img = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = size * S
    d.rounded_rectangle((6 * S, 10 * S, w - 6 * S, w - 4 * S), radius=14 * S, fill=(250, 246, 238), outline=(120, 90, 80), width=2 * S)
    d.rounded_rectangle((6 * S, 10 * S, w - 6 * S, 40 * S), radius=14 * S, fill=(206, 52, 52))
    d.rectangle((6 * S, 28 * S, w - 6 * S, 40 * S), fill=(206, 52, 52))
    for x in (34, size - 34):
        d.rounded_rectangle(((x - 4) * S, 2 * S, (x + 4) * S, 20 * S), radius=4 * S, fill=(90, 70, 70))
    ft = font(MONT, 17 * S, "Bold")
    d.text(((w - ft.getlength(top)) / 2, 15 * S), top, font=ft, fill=(255, 255, 255))
    fb = font(MONT, (52 if len(big) <= 2 else 40) * S, "Bold")
    bb = d.textbbox((0, 0), big, font=fb)
    d.text(((w - (bb[2] - bb[0])) / 2 - bb[0], 44 * S + ((w - 48 * S) - (bb[3] - bb[1])) / 2 - bb[1]), big, font=fb,
           fill=(40, 30, 34))
    return img.resize((size, size), Image.LANCZOS)


def icon_img(name, size=112):
    if name not in R["icons"]:
        try:
            if name.startswith("cal:"):
                _, top, big = name.split(":", 2)
                R["icons"][name] = calendar_icon(top, big, size)
            else:
                from .render import emoji_img
                R["icons"][name] = emoji_img(name, size)
        except Exception:
            R["icons"][name] = None
    return R["icons"][name]


def fade(img, a):
    if a >= 0.999:
        return img
    out = img.copy()
    out.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    return out


def back_ease(x):
    x = min(1.0, max(0.0, x))
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def draw_frame(f):
    fps = R["fps"]
    t = f / fps
    total = R["total"]
    pages, beats = R["pages"], R["beats"]
    pi = max(0, int(np.searchsorted(R["page_starts"], t, side="right")) - 1)
    bi = max(0, int(np.searchsorted(R["beat_starts"], t, side="right")) - 1)
    pg, bt = pages[pi], beats[bi]
    tone = bt.get("tone") or "neutral"
    level = int(R["levels"][f])
    sm = float(R["smooth"][f])

    img = R["bg"].copy()
    halo = R["halo"].rotate(-t * 3, resample=Image.BILINEAR)
    img.alpha_composite(halo, (HEAD_CX - halo.width // 2, HEAD_CY + 20 - halo.height // 2))
    ch = R["char"]
    dy = int(round(4 * math.sin(t * 1.7)))
    img.alpha_composite(ch["body"], (0, dy))

    # --- đầu: biểu cảm + gật / lắc
    xb = t - bt["ss"]
    angle = 1.2 * math.sin(t * 0.9) + 0.8 * sm * math.sin(t * 3.1)
    dyh = -3.0 * sm
    if tone == "bad" and 0 <= xb < 1.3:
        angle += 3.2 * math.sin(2 * math.pi * 2.0 * xb) * (1 - xb / 1.3)
    if tone == "good" and 0 <= xb < 0.9:
        dyh += 9 * math.sin(2 * math.pi * 2.0 * xb) * (1 - xb / 0.9)
    head = head_image(ch, tone, level, bool(R["blinks"][f]))
    if abs(angle) > 0.05:
        head = head.rotate(angle, center=(PIVOT[0] - HB[0], PIVOT[1] - HB[1]), resample=Image.BICUBIC)
    img.alpha_composite(head, (HB[0], HB[1] + dy + int(round(dyh))))

    # --- quả cầu: phát sáng + biểu tượng
    xp = t - pg["t0"]
    flash = 0.55 * math.exp(-max(0.0, xp) / 0.35) if pg.get("icon_change") else 0.0
    ga = min(1.0, 0.42 + 0.22 * math.sin(t * 2.3) + (0.25 if bt.get("glow") else 0) + flash)
    g = fade(ch["glow"], ga)
    img.alpha_composite(g, (540 - 210, 1310 - 210 + dy))
    ic = icon_img(pg.get("icon")) if pg.get("icon") else None
    if ic is not None:
        s = back_ease(xp / 0.4) if pg.get("icon_change") else 1.0
        s = max(0.05, s)
        icn = ic.resize((max(1, int(ic.width * s)), max(1, int(ic.height * s))), Image.BILINEAR) if abs(s - 1) > 0.01 else ic
        fy = 4 * math.sin(t * 2.4)
        img.alpha_composite(fade(icn, min(1.0, xp / 0.2 + 0.0) if pg.get("icon_change") else 1.0),
                            (540 - icn.width // 2, int(1310 - icn.height // 2 + dy + fy)))
    img.alpha_composite(ch["shine"], (440, 1210 + dy))

    # --- chữ to mở đầu
    ov = R["overlays"].get(bi)
    if ov is not None:
        xo = t - bt["t0"]
        end = bt["t1"] - bt["t0"]
        if 0 <= xo <= end:
            s = back_ease(xo / 0.35)
            a = min(1.0, xo / 0.15) * (1 - max(0.0, (xo - (end - 0.3)) / 0.3))
            o = ov.resize((max(1, int(ov.width * s)), max(1, int(ov.height * s))), Image.BILINEAR) if s < 0.995 else ov
            shake = 7 * math.sin(xo * 70) * max(0.0, 1 - xo / 0.5)
            img.alpha_composite(fade(o, max(0.0, a)), (int(540 - o.width / 2 + shake), int(1120 - o.height / 2)))

    if bt.get("cta"):
        draw_cta(img, bt, t)

    # --- phụ đề karaoke
    if t < pg["ss"]:
        cw = -1
    else:
        prog = (t - pg["ss"]) / max(0.05, pg["se"] - pg["ss"])
        cw = current_word(pg["text"], min(1.0, prog)) if prog <= 1.0 else 10 ** 6
    card = karaoke_card(pg["label"], pg["text"], cw)
    a = min(1.0, xp / 0.22)
    cy = CARD_Y + (CARD_H - card.height) // 2
    img.alpha_composite(fade(card, a), (66, cy + int((1 - a) * 14)))

    d = ImageDraw.Draw(img)
    d.rounded_rectangle((108, 1866, 972, 1876), radius=5, fill=(80, 60, 70, 255))
    d.rounded_rectangle((108, 1866, 108 + int(864 * min(1, t / total)), 1876), radius=5, fill=GOLD + (255,))
    return img.convert("RGB")


# ------------------------------------------------------------------ lịch miệng, mắt, trang phụ đề
def mouth_levels(voice, sr, fps, n):
    hop = sr / fps
    if len(voice) == 0:
        return np.zeros(n, np.int8), np.zeros(n, np.float32)
    rms = np.array([np.sqrt(np.mean(voice[int(i * hop):int((i + 1) * hop)] ** 2) + 1e-12) if int(i * hop) < len(voice)
                    else 0.0 for i in range(n)])
    ref = np.percentile(rms[rms > 1e-4], 90) if np.any(rms > 1e-4) else 1
    x = rms / (ref + 1e-9)
    raw = np.digitize(x, [0.12, 0.35, 0.65])
    out = raw.copy()
    for i in range(2, n):
        if out[i - 1] != out[i] and out[i - 1] != out[i - 2]:
            out[i] = out[i - 1]
    sm = np.zeros(n, np.float32)
    a = 0.0
    for i in range(n):
        a = a + (min(1.0, x[i]) - a) * 0.25
        sm[i] = a
    return out.astype(np.int8), sm


def blink_frames(n, fps, seed=5):
    rng = np.random.default_rng(seed)
    b = np.zeros(n, bool)
    t = rng.uniform(1.0, 3.0)
    while t * fps < n:
        i = int(t * fps)
        b[i:i + max(2, int(0.12 * fps))] = True
        t += rng.uniform(2.5, 5.0)
    return b


def split_pages(text, maxlen=92):
    import re
    sents = [s.strip() for s in re.split(r"(?<=[.!?…])\s+", text.strip()) if s.strip()]
    pages, cur = [], ""
    for s in sents:
        if cur and len(cur) + 1 + len(s) > maxlen:
            pages.append(cur)
            cur = s
        else:
            cur = (cur + " " + s).strip()
    if cur:
        pages.append(cur)
    out = []
    for p in pages:
        while len(p) > maxlen + 30 and "," in p[:maxlen + 10]:
            k = p.rfind(",", 0, maxlen + 10)
            out.append(p[:k + 1].strip())
            p = p[k + 1:].strip()
        out.append(p)
    return out


def build_plan(beats, beat_starts, beat_voice_lens, lead, tail):
    """Trả về (pages, beats_timeline). Mỗi trang có thời điểm hiện, bắt đầu và kết thúc lời đọc."""
    import re
    from .knowledge import CHI, EMOJI
    pages, btl = [], []
    last_icon = None
    for i, (b, s0, vl) in enumerate(zip(beats, beat_starts, beat_voice_lens)):
        ss = s0 + lead
        btl.append({"t0": s0, "ss": ss, "t1": ss + vl + tail, "tone": b.get("tone", "neutral"),
                    "overlay": b.get("overlay"), "glow": b.get("glow", False), "sfx": b.get("sfx"),
                    "cta": b.get("cta")})
        ps = split_pages(b["text"])
        weights = [len(p) for p in ps]
        tot = sum(weights) or 1
        acc = 0
        for k, p in enumerate(ps):
            a0 = ss + vl * acc / tot
            acc += weights[k]
            a1 = ss + vl * acc / tot
            icon = b.get("icon")
            m = re.match(r"\s*Tuổi\s+(\w+):", p)
            if m and m.group(1) in CHI:
                icon = EMOJI[CHI.index(m.group(1))]
            pages.append({"t0": s0 if k == 0 else a0, "ss": a0, "se": a1, "label": b["label"], "text": p,
                          "icon": icon, "icon_change": icon != last_icon, "beat": i})
            last_icon = icon
    return pages, btl


# ------------------------------------------------------------------ render song song
def _init_worker(plan):
    init(plan)


def _render_chunk(args):
    f0, f1, out = args
    tmp = out[:-4] + ".tmp.mp4"
    p = subprocess.Popen([ffmpeg_exe(), "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(R["fps"]), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "20", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        p.stdin.write(draw_frame(f).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg lỗi")
    os.replace(tmp, out)
    return out


def render_video(plan, work, workers=None):
    import multiprocessing as mp
    n = len(plan["levels"])
    k = max(1, workers or max(1, (os.cpu_count() or 2) - 1))
    bounds = [round(i * n / k) for i in range(k + 1)]
    jobs = [(bounds[i], bounds[i + 1], str(Path(work) / f"part_{i:02d}.mp4")) for i in range(k) if bounds[i + 1] > bounds[i]]
    if k == 1:
        init(plan)
        return [_render_chunk(j) for j in jobs]
    with mp.get_context("spawn").Pool(k, initializer=_init_worker, initargs=(plan,)) as pool:
        return pool.map(_render_chunk, jobs)
