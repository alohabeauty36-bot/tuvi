"""Sinh kịch bản video từ dữ liệu lịch (không cần AI). LLM (nếu bật) chỉ viết lại câu chữ."""
import datetime as dt
import random
import re
import unicodedata

from .knowledge import (ANIMAL, CHI, DIRECTION, ELEMENT, ELEMENT_COLOR_WORDS, EMOJI, HOURS, REL_KIND,
                        REL_SCORE, day_info, good_bad_days, lucky_colors, lunar_month_name, month_segments,
                        relation, tam_hop_of, LUC_HOP, HAI)

DISCLAIMER = "Nội dung mang tính tham khảo, giải trí"


def ascii_slug(s):
    s = s.replace("đ", "d").replace("Đ", "D")
    s = unicodedata.normalize("NFD", s)
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower().replace(" ", "")


def lunar_day_word(ld):
    return f"mùng {ld}" if ld <= 10 else f"ngày {ld}"


# ------------------------------------------------------------------ kho câu chữ
GOOD_NOTES = [
    "Quý nhân xuất hiện, việc khó hóa dễ", "Tài lộc khởi sắc, dễ có tin vui", "Công việc trôi chảy, được ghi nhận",
    "Tinh thần phấn chấn, gặp nhiều may mắn", "Đàm phán thuận lợi, nên chủ động", "Gia đạo êm ấm, lòng nhẹ nhõm",
]
BAD_NOTES = [
    "Dễ va chạm lời nói, nên nhường nhịn", "Tránh quyết định vội vàng", "Giữ chặt ví tiền, hạn chế chi tiêu",
    "Đi lại cẩn thận, giữ sức khỏe", "Việc dễ trễ hẹn, nên chuẩn bị kỹ", "Bớt nóng nảy để giữ hòa khí",
]
DAY_ADVICE = {
    "Mộc": ("“Gieo hạt hôm nay,\ngặt quả ngày mai”", "Ngày hành Mộc hợp để học hỏi, lên kế hoạch và bắt đầu thói quen mới."),
    "Hỏa": ("“Giữ lửa trong tim,\nđừng để lửa trong lời”", "Ngày hành Hỏa năng lượng dồi dào, nhưng dễ nóng vội. Nói chậm một nhịp sẽ thuận hơn."),
    "Thổ": ("“Vững như đất,\nchậm mà chắc”", "Ngày hành Thổ hợp với việc vun vén, sắp xếp lại công việc và chăm lo gia đình."),
    "Kim": ("“Quyết đoán\nnhưng đừng cứng nhắc”", "Ngày hành Kim thuận cho việc ra quyết định, ký kết, dọn dẹp những gì còn dang dở."),
    "Thủy": ("“Mềm như nước,\nbền bỉ vượt đá”", "Ngày hành Thủy hợp để giao tiếp, kết nối và lắng nghe nhiều hơn nói."),
}
OVERVIEW = {
    "good": [("“Thuận buồm\nxuôi gió”", "Tháng này tuổi {X} gặp nhiều yếu tố hợp: việc dễ thành, quý nhân sẵn sàng giúp đỡ. Nên chủ động nắm bắt cơ hội."),
             ("“Gió đã thuận,\ncứ thế mà đi”", "Vận tháng khá sáng cho tuổi {X}. Những dự định ấp ủ có thể bắt tay thực hiện, nhớ giữ sự khiêm tốn.")],
    "neutral": [("“Bình tĩnh\nlà sức mạnh”", "Tháng này vận của tuổi {X} ở mức trung bình: không quá nổi bật nhưng cũng ít sóng gió. Làm chắc từng việc là thắng."),
                ("“Đi chậm\nmà chắc”", "Tháng của tuổi {X} khá ổn định. Hợp để củng cố nền tảng, sắp xếp lại công việc và tài chính.")],
    "bad": [("“Chậm lại một nhịp\nđể đi xa hơn”", "Tuổi {X} tháng này gặp yếu tố xung hại: dễ mệt mỏi, việc hay trục trặc vào phút chót. Giữ nhịp đều là thắng."),
            ("“Lùi một bước,\ntrời cao biển rộng”", "Tháng này tuổi {X} nên thận trọng hơn thường lệ. Tránh tranh cãi, tránh mạo hiểm, ưu tiên sự an toàn.")],
}
ASPECTS = {
    "congviec": ("CÔNG VIỆC", {
        "good": ["Công việc hanh thông, dễ được cấp trên ghi nhận. Thời điểm tốt để đề xuất ý tưởng mới.",
                 "Có cơ hội mở rộng mối quan hệ, hợp tác thuận lợi. Nên mạnh dạn nhận thêm trách nhiệm."],
        "neutral": ["Công việc ổn định, chưa có đột phá. Tập trung hoàn thành tốt việc đang có.",
                    "Hợp để rà soát, sắp xếp lại kế hoạch. Đừng ôm đồm quá nhiều việc cùng lúc."],
        "bad": ["Dồn sức hoàn tất việc tồn đọng. Chưa nên nhảy việc hay ký hợp đồng lớn vào ngày xung.",
                "Dễ vướng hiểu lầm với đồng nghiệp. Kiểm tra kỹ giấy tờ trước khi gửi đi."],
    }),
    "taichinh": ("TÀI CHÍNH", {
        "good": ["Tài lộc khởi sắc, có thể có khoản thu ngoài dự kiến. Nhớ trích một phần để dành.",
                 "Dòng tiền thuận lợi. Hợp để lên kế hoạch tiết kiệm dài hạn."],
        "neutral": ["Thu chi cân bằng. Lập ngân sách rõ ràng để tránh những khoản phát sinh.",
                    "Tài chính ổn định, chưa nên đầu tư lớn. Ưu tiên giữ tiền mặt."],
        "bad": ["Chi tiêu dễ vượt dự tính. Hạn chế cho vay và đầu tư theo cảm xúc.",
                "Cẩn thận với lời mời chào hấp dẫn. Giữ chặt ví tiền trong những ngày xấu."],
    }),
    "tinhcam": ("TÌNH CẢM", {
        "good": ["Tình cảm ấm áp, người độc thân dễ gặp người hợp ý. Gia đình vui vẻ, hòa thuận.",
                 "Các mối quan hệ gắn kết hơn. Thời điểm đẹp để bày tỏ lòng mình."],
        "neutral": ["Tình cảm bình lặng. Dành thời gian lắng nghe người thân nhiều hơn.",
                    "Không có biến động lớn. Một bữa cơm gia đình sẽ giúp mọi người gần nhau hơn."],
        "bad": ["Áp lực dễ khiến bạn nóng nảy. Nói chậm, nghe nhiều, dành thời gian cho gia đình.",
                "Dễ phát sinh hiểu lầm nhỏ. Bình tĩnh trao đổi thay vì im lặng giận dỗi."],
    }),
    "suckhoe": ("SỨC KHỎE", {
        "good": ["Sức khỏe tốt, tinh thần minh mẫn. Duy trì vận động nhẹ mỗi ngày.",
                 "Năng lượng dồi dào. Đừng vì thế mà thức khuya làm việc quá sức."],
        "neutral": ["Sức khỏe ổn định. Chú ý ăn uống điều độ và ngủ đúng giờ.",
                    "Cơ thể cần nghỉ ngơi hợp lý. Dành thời gian thư giãn cuối tuần."],
        "bad": ["Giữ ấm, ngủ đủ giấc. Cẩn thận khi đi lại, nhất là những ngày đường đông.",
                "Dễ mệt mỏi, căng thẳng. Sắp xếp thời gian nghỉ ngơi, tránh làm việc quá sức."],
    }),
}
HOOKS = {
    "good": [("Tuổi {X} ơi, đừng lướt qua! Tháng {m}/{y} vận đang lên, có {g} ngày đẹp chờ bạn. Lời dặn quan trọng nhất, thầy để cuối video.",
              "TUỔI {XU}\nVẬN ĐANG LÊN!"),
             ("Tuổi {X}, tháng {m} này có tin vui! {g} ngày đẹp bạn nhất định phải nhớ. Nghe hết để biết lời thầy dặn nhé.",
              "TUỔI {XU}\nCÓ TIN VUI!")],
    "neutral": [("Tuổi {X}, đừng lướt qua! Tháng {m}/{y} có {g} ngày đẹp và {b} ngày cần cẩn trọng. Lời dặn quan trọng nhất, thầy để cuối video.",
                 "TUỔI {XU}\nĐỪNG LƯỚT QUA!"),
                ("Tuổi {X} ơi, tháng {m} của bạn sẽ ra sao? Có {b} ngày phải thật cẩn trọng. Xem đến cuối để nghe thầy dặn nhé.",
                 "TUỔI {XU}\nNGHE THẦY DẶN!")],
    "bad": [("Tuổi {X}, đừng lướt qua! Tháng {m}/{y} có {b} ngày bạn phải thật cẩn trọng. Lời dặn quan trọng nhất, thầy để cuối video.",
             "TUỔI {XU}\nCẨN THẬN THÁNG {m}!"),
            ("Tuổi {X} ơi, tháng {m} này cần chậm lại! Có {b} ngày xấu bạn nên tránh. Nghe hết để biết lời thầy dặn nhé.",
             "TUỔI {XU}\nĐỪNG LƯỚT QUA!")],
}
ADVICE = {
    "good": ["Thời cơ đến thì nắm lấy, nhưng nhớ giữ chữ khiêm tốn.", "Gió thuận rồi, cứ vững tay chèo mà đi."],
    "neutral": ["Hãy kiên nhẫn, giữ chữ tín và làm từng việc cho chắc.", "Chậm mà chắc, đều đặn mỗi ngày là thành công."],
    "bad": ["Lùi một bước để tiến hai bước. Bình tĩnh là qua.", "Giữ sức, giữ lời, giữ tiền. Qua tháng này sẽ nhẹ nhõm hơn."],
}
ASPECT_EMOJI = {"congviec": "congviec", "taichinh": "taichinh", "tinhcam": "tinhcam", "suckhoe": "suckhoe"}
NEXT_TONE = {
    "good": "Vận dần khởi sắc, nhiều cơ hội mới",
    "neutral": "Vận ổn định, cứ vững vàng mà đi",
    "bad": "Cần thận trọng hơn, giữ nhịp an toàn",
}


def _tone(score):
    return "good" if score >= 0.8 else "bad" if score <= -0.8 else "neutral"


def month_score(chi, year, month):
    segs = month_segments(year, month)
    total = sum(b - a + 1 for a, b, _ in segs)
    s = sum(REL_SCORE[relation(info["month_chi"], chi)] * (b - a + 1) for a, b, info in segs) / total
    yrel = relation(segs[-1][2]["year_chi"], chi)
    s += 0.5 * REL_SCORE[yrel]
    return s, segs


def find_tet(after: dt.date, within_days=70):
    d = after
    for _ in range(within_days):
        i = day_info(d)
        if i["lunar"][0] == 1 and i["lunar"][1] == 1:
            return d, i
        d += dt.timedelta(days=1)
    return None, None


def rel_word(a, b):
    r = relation(a, b)
    return {"trùng": "trùng", "bình hòa": "bình hòa với"}.get(r, r)


# ------------------------------------------------------------------ kịch bản THÁNG
def build_month_script(chi: int, year: int, month: int, channel="", salt=""):
    rnd = random.Random(f"{chi}-{year}-{month}-{salt}")
    X = CHI[chi]
    score, segs = month_score(chi, year, month)
    tone = _tone(score)
    last = segs[-1][2]
    scenes = []

    scenes.append({
        "type": "intro", "kicker": "TỬ VI", "title": f"TUỔI {X.upper()}", "subtitle": f"THÁNG {month} · {year}",
        "note": f"Năm {last['year_canchi']}", "highlight": chi,
        "voice": f"Tử vi tuổi {X} tháng {month} năm {year}. Tháng này người tuổi {X} cần lưu ý điều gì? Cùng xem ngay nhé.",
    })

    cards, vparts = [], []
    for k, (a, b, info) in enumerate(segs[:3]):
        r = relation(info["month_chi"], chi)
        lm = info["lunar"][1]
        if k == 0 and len(segs) > 1 and info["lunar"][0] > 1:
            pos = "Cuối "
        elif k == len(segs) - 1 and k > 0:
            pos = "Đầu "
        else:
            pos = ""
        name = lunar_month_name(lm)
        line1 = f"{pos}{name} âm lịch"
        cards.append({
            "big": f"{a} – {b}/{month}", "line1": line1[0].upper() + line1[1:],
            "line2": f"tháng {info['month_canchi']}",
            "tag": f"{CHI[info['month_chi']]} {rel_word(info['month_chi'], chi)} {X}", "kind": REL_KIND[r],
        })
        vparts.append(f"từ ngày {a} đến ngày {b} là {name} âm lịch, tháng {info['month_canchi']}, "
                      f"{CHI[info['month_chi']]} {rel_word(info['month_chi'], chi)} {X}")
    yrel = relation(last["year_chi"], chi)
    footer = f"Vẫn trong năm tuổi {last['year_canchi']}" if yrel == "trùng" else f"Năm {last['year_canchi']} · {CHI[last['year_chi']]} {rel_word(last['year_chi'], chi)} {X}"
    tet_d, tet_i = find_tet(dt.date(year, month, 1), 62)
    if tet_d:
        footer += f"\nTết {tet_i['year_canchi']} rơi vào {tet_d.day}/{tet_d.month}/{tet_d.year}"
    scenes.append({
        "type": "cards", "heading": f"THÁNG {month}/{year}\nRƠI VÀO ĐÂU?", "cards": cards, "footer": footer,
        "voice": f"Tháng {month} dương lịch, " + "; ".join(vparts) + ".",
    })

    q, body = rnd.choice(OVERVIEW[tone])
    body = body.format(X=X)
    scenes.append({"type": "quote", "label": "TỔNG QUAN", "quote": q, "body": body,
                   "voice": q.replace("\n", " ").strip("“”") + ". " + body})

    for k, key in enumerate(["congviec", "taichinh", "tinhcam", "suckhoe"]):
        title, pool = ASPECTS[key]
        txt = rnd.choice(pool[tone])
        scenes.append({"type": "aspect", "emoji": ASPECT_EMOJI[key], "title": title, "body": txt,
                       "index": k + 1, "total": 4, "voice": f"Về {title.lower()}. {txt}"})

    good, bad = good_bad_days(chi, year, month)
    gchi = sorted({v for v in good.values()}, key=CHI.index)
    bchi = sorted({v for v in bad.values()}, key=CHI.index)
    scenes.append({
        "type": "calendar", "heading": f"NGÀY TỐT – XẤU\nTHÁNG {month}/{year}", "year": year, "month": month,
        "good": good, "bad": bad,
        "legend_good": "Ngày hợp: " + " · ".join(gchi), "legend_bad": "Nên cẩn trọng: " + " · ".join(bchi),
        "voice": (f"Những ngày hợp với tuổi {X} trong tháng là ngày " + ", ".join(map(str, sorted(good)))
                  + f". Nên cẩn trọng vào các ngày " + ", ".join(map(str, sorted(bad))) + "."),
    })

    el, mother, enemy, colors = lucky_colors(chi)
    scenes.append({
        "type": "luck", "colors": [{"name": n, "rgb": c} for n, c in colors],
        "element_note": f"{X} thuộc {el} · {mother} sinh {el}", "direction": DIRECTION[chi],
        "avoid": f"Hạn chế: màu {ELEMENT_COLOR_WORDS[enemy]}",
        "voice": (f"Màu sắc hợp với tuổi {X} là {', '.join(n.lower() for n, _ in colors)}. "
                  f"Hướng tốt là hướng {DIRECTION[chi].lower()}. "
                  f"Nên hạn chế màu {ELEMENT_COLOR_WORDS[enemy]}."),
    })

    nm, ny = (month % 12) + 1, year + (month == 12)
    nscore, nsegs = month_score(chi, ny, nm)
    ntone = _tone(nscore)
    ntet, ntet_i = find_tet(dt.date(ny, nm, 1), 28)
    if ntet:
        title = f"Tết {ntet_i['year_canchi']}"
        r = relation(ntet_i['year_chi'], chi)
        body = f"{X} – {CHI[ntet_i['year_chi']]} {r}\n{NEXT_TONE[ntone]}"
        body_voice = f"bước sang năm {ntet_i['year_canchi']}, {X} và {CHI[ntet_i['year_chi']]} {r}. {NEXT_TONE[ntone]}"
    else:
        title = f"Tháng {nm}/{ny}"
        body = NEXT_TONE[ntone]
        body_voice = NEXT_TONE[ntone].lower()
    scenes.append({
        "type": "outro", "kicker": f"SANG THÁNG {nm}", "title": title, "body": body,
        "cta": "Theo dõi để xem tử vi 12 con giáp mỗi tháng", "disclaimer": DISCLAIMER,
        "voice": f"Sang tháng {nm}, {body_voice}. Hãy theo dõi kênh để xem tử vi 12 con giáp mỗi tháng nhé.",
    })

    slug = ascii_slug(X)
    caption_short = {"good": "tháng nhiều may mắn", "neutral": "tháng ổn định, làm chắc từng việc",
                     "bad": "tháng cần chậm lại một nhịp"}[tone]

    # --- lời thoại cho kiểu "Thầy tử vi"
    seen, rels = [], []
    for a, b, info in segs:
        if info["month_canchi"] not in seen:
            seen.append(info["month_canchi"])
            rels.append(f"tháng {info['month_canchi']}, {CHI[info['month_chi']]} {rel_word(info['month_chi'], chi)} {X}")
    facts_line = "Tháng này đi qua " + " và ".join(rels) + "."
    if yrel == "trùng":
        facts_line += f" Bạn vẫn đang trong năm tuổi {last['year_canchi']}."
    asp = {sc["title"]: sc["body"] for sc in scenes if sc["type"] == "aspect"}
    gd = ", ".join(map(str, sorted(good)))
    bd = ", ".join(map(str, sorted(bad)))
    hook, overlay = rnd.choice(HOOKS[tone])
    fmt = dict(X=X, XU=X.upper(), m=month, y=year, g=len(good), b=len(bad))
    beats = [
        {"label": "ĐỪNG LƯỚT QUA!", "text": hook.format(**fmt), "overlay": overlay.format(**fmt), "tone": tone,
         "icon": EMOJI[chi], "sfx": "drum"},
        {"label": "TỔNG QUAN", "text": facts_line + " " + next(x for x in scenes if x["type"] == "quote")["body"],
         "tone": tone, "icon": "sao"},
        {"label": "CÔNG VIỆC", "text": asp["CÔNG VIỆC"], "tone": tone, "icon": "congviec"},
        {"label": "TÀI LỘC", "text": asp["TÀI CHÍNH"], "tone": tone, "icon": "taichinh"},
        {"label": "TÌNH DUYÊN", "text": asp["TÌNH CẢM"], "tone": tone, "icon": "tinhcam"},
        {"label": "SỨC KHỎE", "text": asp["SỨC KHỎE"], "tone": tone, "icon": "suckhoe"},
        {"label": "NGÀY ĐẸP TRONG THÁNG", "text": f"Ngày đẹp: {gd}. Nên cẩn trọng các ngày: {bd}.", "tone": "good",
         "icon": f"cal:THÁNG:{month}", "sfx": "drum", "glow": True},
        {"label": "MÀU & HƯỚNG MAY MẮN",
         "text": f"Màu hợp: {', '.join(n.lower() for n, _ in colors)}. Hướng tốt: {DIRECTION[chi].lower()}.",
         "tone": "good", "icon": "la"},
        {"label": "LỜI THẦY NHẮN",
         "text": rnd.choice(ADVICE[tone]) + f" Bạn tuổi {X} sinh năm nào? Bình luận năm sinh của mình nhé!",
         "tone": "good" if tone != "bad" else "neutral", "icon": "hoasen"},
    ]
    head = {"kicker": "TỬ VI 12 CON GIÁP", "title": f"TUỔI {X.upper()}", "sub": f"THÁNG {month} • {year}"}
    return {
        "head": head, "beats": beats,
        "kind": "thang", "key": f"thang-{slug}-{year}-{month:02d}",
        "title": f"Tử vi tuổi {X} tháng {month}/{year}",
        "header": f"TỬ VI TUỔI {X.upper()}  ·  THÁNG {month}/{year}",
        "caption": f"Tử vi tuổi {X} tháng {month}/{year}: {caption_short}. Tuổi {X} thấy đúng không? 👇",
        "hashtags": ["#tuvi", f"#tuoi{slug}", "#congiap", "#phongthuy", f"#tuvi{year}", "#xuhuong"],
        "tone": tone, "highlight": chi, "scenes": scenes,
        "facts": {"chi": X, "year": year, "month": month, "tone": tone,
                  "segments": [(a, b, i["lunar_str"], i["month_canchi"], relation(i["month_chi"], chi)) for a, b, i in segs],
                  "good_days": good, "bad_days": bad},
    }


# ------------------------------------------------------------------ kịch bản NGÀY
def build_day_script(d: dt.date, label="HÔM NAY", channel="", salt=""):
    rnd = random.Random(f"day-{d.isoformat()}-{salt}")
    info = day_info(d)
    dc = info["day_chi"]
    lab = label.lower()
    ld, lm, ly, _ = info["lunar"]
    scenes = [{
        "type": "intro", "kicker": f"TỬ VI {label}", "title": "12 CON GIÁP",
        "subtitle": f"{info['weekday'].upper()} · {d.day:02d}/{d.month:02d}/{d.year}",
        "note": f"Ngày {info['day_canchi']} · {info['lunar_str']} âm lịch", "highlight": dc,
        "voice": (f"Tử vi {lab}, {info['weekday']}, ngày {d.day} tháng {d.month} năm {d.year}, tức {lunar_day_word(ld)} "
                  f"{lunar_month_name(lm)} âm lịch, ngày {info['day_canchi']}. Cùng xem con giáp nào gặp may nhé."),
    }]
    lucky = tam_hop_of(dc) + [LUC_HOP[dc]]
    notes = rnd.sample(GOOD_NOTES, 3)
    scenes.append({
        "type": "ranking", "heading": "CON GIÁP MAY MẮN", "kind": "good",
        "items": [{"chi": c, "emoji": EMOJI[c], "name": f"Tuổi {CHI[c]}", "note": n} for c, n in zip(lucky, notes)],
        "voice": (f"Ba con giáp may mắn nhất {lab} là tuổi {CHI[lucky[0]]}, tuổi {CHI[lucky[1]]} và tuổi {CHI[lucky[2]]}. "
                  f"Tuổi {CHI[lucky[0]]}: {notes[0].lower()}. Tuổi {CHI[lucky[1]]}: {notes[1].lower()}. "
                  f"Tuổi {CHI[lucky[2]]}: {notes[2].lower()}."),
    })
    careful = [(dc + 6) % 12, HAI[dc]]
    bnotes = rnd.sample(BAD_NOTES, 2)
    scenes.append({
        "type": "ranking", "heading": "CẦN CẨN TRỌNG", "kind": "bad",
        "items": [{"chi": c, "emoji": EMOJI[c], "name": f"Tuổi {CHI[c]}", "note": n} for c, n in zip(careful, bnotes)],
        "voice": (f"Ngược lại, tuổi {CHI[careful[0]]} và tuổi {CHI[careful[1]]} cần cẩn trọng hơn. "
                  f"Tuổi {CHI[careful[0]]}: {bnotes[0].lower()}. Tuổi {CHI[careful[1]]}: {bnotes[1].lower()}."),
    })
    hd = info["hoang_dao"]
    scenes.append({
        "type": "hours", "heading": "GIỜ HOÀNG ĐẠO", "hours": [{"chi": CHI[h], "range": HOURS[h]} for h in hd],
        "note": "Khung giờ thuận lợi để khởi sự việc quan trọng",
        "voice": "Giờ hoàng đạo " + lab + " gồm: " + ", ".join(f"giờ {CHI[h]}" for h in hd)
                 + ". Đây là những khung giờ thuận lợi để bắt đầu việc quan trọng.",
    })
    el = ELEMENT[dc]
    q, body = DAY_ADVICE[el]
    scenes.append({"type": "quote", "label": "LỜI KHUYÊN", "quote": q, "body": body,
                   "voice": q.replace("\n", " ").strip("“”") + ". " + body})
    scenes.append({
        "type": "outro", "kicker": "CHÚC BẠN", "title": "Một ngày bình an", "body": "Bạn thuộc con giáp nào?\nBình luận bên dưới nhé",
        "cta": "Theo dõi để xem tử vi mỗi ngày", "disclaimer": DISCLAIMER,
        "voice": "Bạn thuộc con giáp nào? Bình luận bên dưới nhé. Theo dõi kênh để xem tử vi mỗi ngày. Chúc bạn một ngày bình an.",
    })
    ds = f"{d.day:02d}/{d.month:02d}/{d.year}"
    beats = [
        {"label": "ĐỪNG LƯỚT QUA!", "text": f"3 con giáp gặp may lớn {lab}! Bạn có trong đó không? "
                                            f"Lời dặn quan trọng nhất, thầy để cuối video.",
         "overlay": f"3 CON GIÁP\nGẶP MAY {label}!", "tone": "good", "icon": "sao", "sfx": "drum"},
        {"label": f"{label} LÀ NGÀY GÌ?", "text": f"{info['weekday']}, ngày {d.day}/{d.month}/{d.year}, tức "
                                                 f"{lunar_day_word(ld)} {lunar_month_name(lm)} âm lịch, ngày {info['day_canchi']}.",
         "tone": "neutral", "icon": f"cal:THÁNG {d.month}:{d.day}"},
        {"label": "CON GIÁP MAY MẮN", "text": " ".join(f"Tuổi {CHI[c]}: {n.lower()}." for c, n in zip(lucky, notes)),
         "tone": "good", "icon": "la", "sfx": "drum", "glow": True},
        {"label": "CẦN CẨN TRỌNG", "text": " ".join(f"Tuổi {CHI[c]}: {n.lower()}." for c, n in zip(careful, bnotes)),
         "tone": "bad", "icon": "sao"},
        {"label": "GIỜ HOÀNG ĐẠO", "text": "Giờ " + ", ".join(CHI[h] for h in hd) + ". Hợp để khởi sự việc quan trọng.",
         "tone": "neutral", "icon": "dongho"},
        {"label": "LỜI THẦY NHẮN", "text": body + " Bạn tuổi gì? Bình luận con giáp của mình bên dưới nhé!",
         "tone": "good", "icon": "hoasen"},
    ]
    head = {"kicker": f"TỬ VI {label}", "title": "12 CON GIÁP",
            "sub": f"{info['weekday'].upper()} • {d.day:02d}/{d.month:02d}/{d.year}"}
    return {
        "head": head, "beats": beats,
        "kind": "ngay", "key": f"ngay-{d.isoformat()}",
        "title": f"Tử vi {lab} {ds} của 12 con giáp",
        "header": f"TỬ VI {label}  ·  {ds}",
        "caption": f"Tử vi {lab} {info['weekday']} {ds}: tuổi {CHI[lucky[0]]}, {CHI[lucky[1]]}, {CHI[lucky[2]]} gặp may! Bạn tuổi gì? 👇",
        "hashtags": ["#tuvi", "#tuvihangngay", "#congiap", "#phongthuy", "#xuhuong"],
        "tone": "neutral", "highlight": dc, "scenes": scenes,
        "facts": {"date": ds, "weekday": info["weekday"], "lunar": info["lunar_str"], "day": info["day_canchi"],
                  "lucky": [CHI[c] for c in lucky], "careful": [CHI[c] for c in careful],
                  "hoang_dao": [CHI[h] for h in hd]},
    }
