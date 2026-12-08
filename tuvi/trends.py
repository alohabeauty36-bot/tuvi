"""Tìm chủ đề tử vi đang được quan tâm trong ngày.

Nguồn: Google News RSS (tiêu đề bài báo), gợi ý tìm kiếm Google, Google Trends RSS (VN).
Chỉ dùng TIÊU ĐỀ làm tín hiệu để đếm con giáp/chủ đề được nhắc nhiều — không sao chép nội dung bài.
"""
import collections
import datetime as dt
import json
import logging
import re
import urllib.parse
import xml.etree.ElementTree as ET

import requests

from .knowledge import ANIMAL, CHI

log = logging.getLogger(__name__)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}

ANIMAL_ALIASES = {i: [CHI[i].lower(), ANIMAL[i].lower()] for i in range(12)}
ANIMAL_ALIASES[11] += ["lợn"]
ANIMAL_ALIASES[2] += ["cọp"]
ANIMAL_ALIASES[5] += ["tị"]
# "Tý" và "Tỵ" dễ lẫn, chỉ đếm khi có chữ "tuổi"/"con giáp"/"người" đứng trước, hoặc tên con vật.
STRICT = {0, 5}

TIME_HINTS = {
    "hôm nay": "today", "ngày mai": "tomorrow", "tuần": "week", "tháng": "month", "năm": "year",
}


def _get(url, timeout=12):
    r = requests.get(url, headers=UA, timeout=timeout)
    r.raise_for_status()
    return r


def google_news_titles(query: str, limit=60):
    url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
        {"q": f"{query} when:2d", "hl": "vi", "gl": "VN", "ceid": "VN:vi"})
    root = ET.fromstring(_get(url).content)
    titles = []
    for item in root.iter("item"):
        t = item.findtext("title") or ""
        titles.append(re.sub(r"\s+-\s+[^-]+$", "", t).strip())  # bỏ tên báo ở cuối
    return titles[:limit]


def google_suggest(query: str):
    url = "https://suggestqueries.google.com/complete/search?" + urllib.parse.urlencode(
        {"client": "firefox", "hl": "vi", "gl": "vn", "q": query})
    data = json.loads(_get(url).content.decode("utf-8", "ignore"))
    return data[1] if len(data) > 1 else []


def google_trends_vn():
    root = ET.fromstring(_get("https://trends.google.com/trending/rss?geo=VN").content)
    return [(i.findtext("title") or "").strip() for i in root.iter("item")]


def count_chi(texts):
    cnt = collections.Counter()
    for t in texts:
        low = " " + t.lower() + " "
        for i, names in ANIMAL_ALIASES.items():
            hit = False
            for n in names:
                if i in STRICT and n in (CHI[i].lower(), "tị"):
                    pat = rf"(tuổi|con giáp|người|cầm tinh|tuổi\s+\w+)\s+{n}\b"
                else:
                    pat = rf"(?<!\w){re.escape(n)}(?!\w)"
                if re.search(pat, low):
                    hit = True
                    break
            if hit:
                cnt[i] += 1
    return cnt


def gather(queries, use_trends=True):
    """Trả về dict: titles, suggestions, chi_rank [(chi, score)], hints."""
    titles, sugg = [], []
    for q in queries:
        try:
            titles += google_news_titles(q)
        except Exception as e:
            log.warning("Google News lỗi (%s): %s", q, e)
        try:
            sugg += google_suggest(q)
        except Exception as e:
            log.warning("Google Suggest lỗi (%s): %s", q, e)
    trend_hits = []
    if use_trends:
        try:
            kw = ("tử vi", "con giáp", "phong thủy", "tuổi", "âm lịch", "tết")
            trend_hits = [t for t in google_trends_vn() if any(k in t.lower() for k in kw)]
        except Exception as e:
            log.warning("Google Trends lỗi: %s", e)
    titles = list(dict.fromkeys(titles))
    sugg = list(dict.fromkeys(sugg))
    cnt = count_chi(titles) + count_chi(sugg) + count_chi(trend_hits * 3)
    hints = collections.Counter()
    for t in titles + sugg:
        low = t.lower()
        for k, v in TIME_HINTS.items():
            if k in low:
                hints[v] += 1
    return {
        "titles": titles, "suggestions": sugg, "trends": trend_hits,
        "chi_rank": cnt.most_common(), "hints": dict(hints),
    }


def pick_chi(report, n, avoid=(), day=None):
    """Chọn n con giáp: ưu tiên con giáp được nhắc nhiều; thiếu thì xoay vòng theo ngày."""
    day = day or dt.date.today()
    chosen = [c for c, _ in report.get("chi_rank", []) if c not in avoid][:n]
    k = day.toordinal()
    while len(chosen) < n:
        c = (k * 5) % 12
        if c not in chosen and c not in avoid:
            chosen.append(c)
        k += 1
    return chosen
