"""Kiến thức nền: 12 con giáp, ngũ hành, quan hệ hợp – xung, giờ hoàng đạo."""
import datetime as dt
from . import amlich

CHI = ["Tý", "Sửu", "Dần", "Mão", "Thìn", "Tỵ", "Ngọ", "Mùi", "Thân", "Dậu", "Tuất", "Hợi"]
HAN = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
ANIMAL = ["Chuột", "Trâu", "Hổ", "Mèo", "Rồng", "Rắn", "Ngựa", "Dê", "Khỉ", "Gà", "Chó", "Heo"]
EMOJI = ["chuot", "trau", "ho", "meo", "rong", "ran", "ngua", "de", "khi", "ga", "cho", "heo"]
SLUG = ["ty", "suu", "dan", "mao", "thin", "ti", "ngo", "mui", "than", "dau", "tuat", "hoi"]

# Ngũ hành của địa chi
ELEMENT = ["Thủy", "Thổ", "Mộc", "Mộc", "Thổ", "Hỏa", "Hỏa", "Thổ", "Kim", "Kim", "Thổ", "Thủy"]
GENERATES = {"Mộc": "Hỏa", "Hỏa": "Thổ", "Thổ": "Kim", "Kim": "Thủy", "Thủy": "Mộc"}
CONTROLS = {"Thủy": "Hỏa", "Hỏa": "Kim", "Kim": "Mộc", "Mộc": "Thổ", "Thổ": "Thủy"}
ELEMENT_COLORS = {
    "Hỏa": [("Đỏ", (200, 55, 45)), ("Cam", (224, 123, 46)), ("Tím", (123, 75, 176)), ("Hồng", (214, 98, 140))],
    "Thổ": [("Vàng", (214, 172, 60)), ("Nâu đất", (150, 100, 60)), ("Be", (214, 190, 150))],
    "Kim": [("Trắng", (236, 236, 236)), ("Bạc", (176, 182, 190)), ("Ánh kim", (212, 186, 120))],
    "Thủy": [("Đen", (40, 40, 48)), ("Xanh dương", (52, 100, 190)), ("Xanh biển", (40, 140, 170))],
    "Mộc": [("Xanh lá", (62, 142, 90)), ("Xanh rêu", (104, 128, 64))],
}
ELEMENT_COLOR_WORDS = {
    "Hỏa": "đỏ, cam, tím", "Thổ": "vàng, nâu đất", "Kim": "trắng, bạc",
    "Thủy": "đen, xanh dương", "Mộc": "xanh lá",
}
DIRECTION = ["Chính Bắc", "Đông Bắc", "Đông Bắc", "Chính Đông", "Đông Nam", "Đông Nam",
             "Chính Nam", "Tây Nam", "Tây Nam", "Chính Tây", "Tây Bắc", "Tây Bắc"]

TAM_HOP = [{8, 0, 4}, {5, 9, 1}, {2, 6, 10}, {11, 3, 7}]
LUC_HOP = {0: 1, 1: 0, 2: 11, 11: 2, 3: 10, 10: 3, 4: 9, 9: 4, 5: 8, 8: 5, 6: 7, 7: 6}
HAI = {0: 7, 7: 0, 1: 6, 6: 1, 2: 5, 5: 2, 3: 4, 4: 3, 8: 11, 11: 8, 9: 10, 10: 9}

HOURS = ["23h–1h", "1h–3h", "3h–5h", "5h–7h", "7h–9h", "9h–11h",
         "11h–13h", "13h–15h", "15h–17h", "17h–19h", "19h–21h", "21h–23h"]
HOANG_DAO = {  # chi của ngày -> 6 giờ hoàng đạo
    (2, 8): [0, 1, 4, 5, 7, 10],
    (3, 9): [0, 2, 3, 6, 7, 9],
    (4, 10): [2, 4, 5, 8, 9, 11],
    (5, 11): [1, 4, 6, 7, 10, 11],
    (0, 6): [0, 1, 3, 6, 8, 9],
    (1, 7): [2, 3, 5, 8, 10, 11],
}
WEEKDAY = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
NUM_WORD = {1: "Giêng", 12: "Chạp"}


def chi_index(name: str) -> int:
    n = name.strip().lower()
    for i, (c, s, a) in enumerate(zip(CHI, SLUG, ANIMAL)):
        if n in (c.lower(), s, a.lower()):
            return i
    raise ValueError(f"Không nhận ra con giáp: {name}")


def tam_hop_of(i):
    return sorted(next(g for g in TAM_HOP if i in g) - {i})


def relation(a: int, b: int) -> str:
    """Quan hệ của chi a đối với chi b."""
    if a == b:
        return "trùng"
    if b in tam_hop_of(a):
        return "tam hợp"
    if LUC_HOP[a] == b:
        return "lục hợp"
    if (a + 6) % 12 == b:
        return "xung"
    if HAI[a] == b:
        return "hại"
    return "bình hòa"


REL_SCORE = {"tam hợp": 2, "lục hợp": 2, "trùng": -0.5, "xung": -2, "hại": -1, "bình hòa": 0}
REL_KIND = {"tam hợp": "good", "lục hợp": "good", "xung": "bad", "hại": "bad", "trùng": "neutral", "bình hòa": "neutral"}


def lunar_month_name(m: int) -> str:
    return f"tháng {NUM_WORD.get(m, m)}"


def day_info(d: dt.date) -> dict:
    ld, lm, ly, leap = amlich.solar_to_lunar(d.day, d.month, d.year)
    dcan, dchi = amlich.can_chi_day(d.day, d.month, d.year)
    mcan, mchi = amlich.can_chi_month(lm, ly)
    ycan, ychi = amlich.can_chi_year(ly)
    di = CHI.index(dchi)
    hd = next(v for k, v in HOANG_DAO.items() if di in k)
    return {
        "date": d, "weekday": WEEKDAY[d.weekday()],
        "lunar": (ld, lm, ly, leap), "lunar_str": f"{ld}/{lm}{' nhuận' if leap else ''}",
        "day_canchi": f"{dcan} {dchi}", "day_chi": di,
        "month_canchi": f"{mcan} {mchi}", "month_chi": CHI.index(mchi),
        "year_canchi": f"{ycan} {ychi}", "year_chi": CHI.index(ychi),
        "hoang_dao": hd,
    }


def month_segments(year: int, month: int):
    """Các tháng âm lịch phủ lên một tháng dương lịch: [(ngày đầu, ngày cuối, info)]."""
    d = dt.date(year, month, 1)
    segs = []
    while d.month == month:
        info = day_info(d)
        key = (info["lunar"][1], info["lunar"][2], info["lunar"][3])
        if not segs or segs[-1][3] != key:
            segs.append([d.day, d.day, info, key])
        else:
            segs[-1][1] = d.day
        d += dt.timedelta(days=1)
    return [(a, b, info) for a, b, info, _ in segs]


def days_in_month(year, month):
    nxt = dt.date(year + (month == 12), month % 12 + 1, 1)
    return (nxt - dt.timedelta(days=1)).day


def good_bad_days(chi: int, year: int, month: int):
    good, bad = {}, {}
    for day in range(1, days_in_month(year, month) + 1):
        dchi = day_info(dt.date(year, month, day))["day_chi"]
        r = relation(chi, dchi)
        if r in ("tam hợp", "lục hợp"):
            good[day] = CHI[dchi]
        elif r in ("xung", "hại"):
            bad[day] = CHI[dchi]
    return good, bad


def lucky_colors(chi: int):
    el = ELEMENT[chi]
    mother = next(k for k, v in GENERATES.items() if v == el)
    enemy = next(k for k, v in CONTROLS.items() if v == el)
    colors = ELEMENT_COLORS[el][:3]
    colors += ELEMENT_COLORS[mother][: 4 - len(colors)]
    return el, mother, enemy, colors
