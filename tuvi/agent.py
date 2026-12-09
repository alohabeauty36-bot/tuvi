"""Agent AI Claude: tự tìm trend tử vi trên web và tự viết kịch bản video.

Hai việc, mỗi việc một model hợp giá:
  1. find_trends()  – Claude Haiku 5.5 (rẻ nhất) + công cụ tìm kiếm web của Claude. Kết quả lưu
                      vào data/ai_trends.json và dùng lại trong nhiều giờ (mặc định 12 giờ),
                      nên một ngày thường chỉ tìm 1–2 lần.
  2. write_script() – Claude (mặc định Sonnet 5.5) viết lại toàn bộ lời thoại theo trend hôm nay.
                      Dữ kiện (ngày, can chi, ngày tốt xấu, giờ hoàng đạo) vẫn do phần mềm tự tính,
                      Claude chỉ viết lời. Có bước kiểm tra: câu nào Claude tự thêm con số lạ thì
                      bỏ câu đó, giữ câu gốc.

Cách tiết kiệm chi phí:
  - Prompt caching: phần hướng dẫn dài + bản tin trend được cache, các kịch bản sau trong cùng
    lô chỉ trả ~5–10% giá cho phần này.
  - Tắt "suy nghĩ" (thinking) và effort "low" cho việc viết lời: không trả tiền token suy nghĩ.
  - Giới hạn max_tokens, giới hạn số lần tìm web, cache kết quả trend.
  - Trước khi tìm web, đưa sẵn tiêu đề tin tức + gợi ý Google (lấy miễn phí) cho Claude,
    nên Claude cần ít lượt tìm hơn.
  - Ngân sách tháng (USD): vượt thì tự ngừng gọi Claude, dùng kịch bản gốc, không mất thêm tiền.
  - Lỗi gì cũng quay về kịch bản gốc, video vẫn được làm.
"""
import copy
import datetime as dt
import json
import logging
import os
import re
import threading
from pathlib import Path

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TREND_FILE = DATA / "ai_trends.json"
USAGE_FILE = DATA / "ai_usage.json"

USD_VND = 26000
WEB_SEARCH_USD = 0.01  # $10 cho 1000 lượt tìm

# Giá mỗi triệu token (USD): vào, ra, đọc cache. Ghi cache = 1,25 × giá vào.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-opus-5-5": (4.00, 20.00, 0.20),
}

SCRIPT_MODELS = [
    {"id": "claude-haiku-5-5", "name": "Claude Haiku 5.5", "tag": "Rẻ nhất",
     "desc": "Khoảng 10–20 đồng mỗi kịch bản. Câu chữ gọn, đơn giản."},
    {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5", "tag": "Khuyên dùng",
     "desc": "Khoảng 300–500 đồng mỗi kịch bản. Lời thoại tự nhiên, cuốn hút."},
    {"id": "claude-opus-5-5", "name": "Claude Opus 5.5", "tag": "Cao cấp",
     "desc": "Khoảng 700–1.000 đồng mỗi kịch bản. Viết trau chuốt nhất."},
]
TREND_MODELS = [
    {"id": "claude-haiku-5-5", "name": "Claude Haiku 5.5", "tag": "Khuyên dùng",
     "desc": "Rẻ nhất. Tìm và tóm tắt trend là việc nhẹ, Haiku làm đủ tốt."},
    {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5", "tag": "Kỹ hơn",
     "desc": "Phân tích trend sâu hơn, giá gấp khoảng 20 lần Haiku."},
]
DEFAULTS = {
    "enabled": False,
    "script_model": "claude-sonnet-5-5",
    "trend_model": "claude-haiku-5-5",
    "web_search": True,
    "max_searches": 3,
    "trend_cache_hours": 12,
    "monthly_budget_usd": 5,
}

_lock = threading.Lock()


class AgentError(Exception):
    pass


# ------------------------------------------------------------------ cài đặt, key, client
def settings(cfg):
    a = dict(DEFAULTS)
    a.update({k: v for k, v in (cfg.get("agent") or {}).items() if v not in (None, "")})
    return a


def enabled(cfg):
    return bool(settings(cfg).get("enabled"))


def api_key(cfg):
    llm = cfg.get("llm") or {}
    if llm.get("provider") == "anthropic":
        k = os.environ.get(llm.get("api_key_env") or "", "") or llm.get("api_key", "")
        if k:
            return k
    return os.environ.get("ANTHROPIC_API_KEY", "")


def _client(cfg):
    try:
        import anthropic
    except ImportError:
        raise AgentError("Thiếu thư viện anthropic. Mở lại phần mềm bằng AppTuVi.bat để tự cài.")
    key = api_key(cfg)
    if not key:
        raise AgentError("Chưa có API key Claude. Vào Cài đặt > AI, chọn Anthropic Claude và dán API key.")
    return anthropic.Anthropic(api_key=key, timeout=120, max_retries=2)


def _friendly(e):
    """Đổi lỗi của Claude thành câu tiếng Việt dễ hiểu."""
    try:
        import anthropic
    except ImportError:
        return str(e)
    if isinstance(e, AgentError):
        return str(e)
    if isinstance(e, anthropic.AuthenticationError):
        return "API key Claude không đúng hoặc đã bị thu hồi."
    if isinstance(e, anthropic.PermissionDeniedError):
        return "API key không có quyền dùng model này."
    if isinstance(e, anthropic.NotFoundError):
        return "Không có model này. Chọn lại model trong Cài đặt."
    if isinstance(e, anthropic.RateLimitError):
        return "Vượt giới hạn gọi API hoặc tài khoản Claude hết tiền. Kiểm tra trên console.anthropic.com."
    if isinstance(e, anthropic.APIConnectionError):
        return "Không kết nối được tới Claude. Kiểm tra Internet."
    if isinstance(e, anthropic.APIStatusError):
        return f"Claude báo lỗi (mã {e.status_code}): {str(e.message)[:160]}"
    return str(e)[:200]


def _thinking_off(model):
    """Tắt suy nghĩ để không trả tiền token suy nghĩ. Opus 5.5 không cho tắt -> chỉ hạ effort."""
    if model.startswith("claude-sonnet-5-5"):
        return {"type": "between_tools"}
    if model.startswith("claude-haiku"):
        return {"type": "disabled"}
    return None


def _create(client, **kw):
    """Gọi Claude; nếu model không nhận kiểu tắt suy nghĩ thì gửi lại không có tham số đó."""
    import anthropic
    try:
        return client.messages.create(**kw)
    except anthropic.BadRequestError as e:
        if "thinking" in kw and "thinking" in str(e.message).lower():
            kw.pop("thinking")
            return client.messages.create(**kw)
        raise


def _text(resp):
    return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")


def _extract_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise AgentError("Claude không trả về JSON")
    return json.loads(m.group(0))


# ------------------------------------------------------------------ đo chi phí
def _cost(model, usage, searches=0):
    pin, pout, pcache = PRICES.get(model, PRICES["claude-sonnet-5-5"])
    g = lambda k: int(getattr(usage, k, 0) or 0)  # noqa: E731
    usd = (g("input_tokens") * pin + g("output_tokens") * pout + g("cache_read_input_tokens") * pcache
           + g("cache_creation_input_tokens") * pin * 1.25) / 1e6
    return usd + searches * WEB_SEARCH_USD


def _searches(usage):
    stu = getattr(usage, "server_tool_use", None)
    return int(getattr(stu, "web_search_requests", 0) or 0) if stu else 0


def _read_usage():
    try:
        return json.loads(USAGE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _record(kind, model, usage, searches=0):
    usd = _cost(model, usage, searches)
    month = dt.date.today().strftime("%Y-%m")
    with _lock:
        data = _read_usage()
        m = data.setdefault(month, {"calls": 0, "usd": 0.0, "scripts": 0, "trends": 0, "searches": 0,
                                    "input": 0, "output": 0, "cache_read": 0})
        m["calls"] += 1
        m["usd"] = round(m["usd"] + usd, 6)
        if kind in ("script", "trend"):
            m[kind + "s"] += 1
        m["searches"] += searches
        m["input"] += int(getattr(usage, "input_tokens", 0) or 0) + int(getattr(usage, "cache_creation_input_tokens", 0) or 0)
        m["output"] += int(getattr(usage, "output_tokens", 0) or 0)
        m["cache_read"] += int(getattr(usage, "cache_read_input_tokens", 0) or 0)
        DATA.mkdir(parents=True, exist_ok=True)
        USAGE_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("Claude %s %s xong: %s token vào (%s đọc từ cache), %s token ra%s, ~%s đ",
             model, {"script": "viết kịch bản", "trend": "tìm trend"}.get(kind, "thử kết nối"),
             getattr(usage, "input_tokens", 0), getattr(usage, "cache_read_input_tokens", 0),
             getattr(usage, "output_tokens", 0), f", {searches} lượt tìm web" if searches else "",
             f"{usd * USD_VND:,.0f}".replace(",", "."))
    return usd


def usage_summary():
    data = _read_usage()
    month = dt.date.today().strftime("%Y-%m")
    m = data.get(month, {})
    usd = float(m.get("usd", 0))
    return {"month": month, "usd": round(usd, 4), "vnd": round(usd * USD_VND), "calls": m.get("calls", 0),
            "scripts": m.get("scripts", 0), "trends": m.get("trends", 0), "searches": m.get("searches", 0),
            "cache_read": m.get("cache_read", 0), "input": m.get("input", 0), "output": m.get("output", 0)}


def _check_budget(cfg):
    budget = float(settings(cfg).get("monthly_budget_usd") or 0)
    if budget > 0 and usage_summary()["usd"] >= budget:
        raise AgentError(f"Đã dùng hết ngân sách AI tháng này ({budget} USD). Tăng ngân sách trong Cài đặt nếu muốn dùng tiếp.")


# ------------------------------------------------------------------ 1. TÌM TREND
TREND_SYSTEM = """Bạn là trợ lý nghiên cứu xu hướng cho một kênh TikTok tử vi tiếng Việt (tử vi 12 con giáp, ngày tốt xấu, phong thủy).
Nhiệm vụ: tìm xem HÔM NAY người Việt đang quan tâm gì về tử vi, con giáp, phong thủy, lịch âm, để kênh làm video bắt trend.

Cách làm (tiết kiệm):
- Đọc kỹ "Tín hiệu miễn phí" được gửi kèm trước (tiêu đề báo, gợi ý tìm kiếm Google). Nếu đã đủ rõ thì không cần tìm web.
- Chỉ tìm web khi cần, mỗi lượt một truy vấn tiếng Việt ngắn, nhắm vào tin trong 1–3 ngày gần đây (ngày lễ, sự kiện, năm tuổi, Tết, thủy nghịch, ngày đẹp...).
- Không bịa. Không chép nguyên văn bài báo, chỉ tóm ý.

Trả về DUY NHẤT một JSON (không viết gì thêm) theo mẫu:
{"summary": "2–3 câu tóm tắt xu hướng hôm nay",
 "hot_chi": ["tên con giáp theo can chi: Tý, Sửu, Dần, Mão, Thìn, Tỵ, Ngọ, Mùi, Thân, Dậu, Tuất, Hợi"],
 "topics": [{"title": "chủ đề ngắn", "why": "vì sao đang hot", "angle": "gợi ý góc làm video"}],
 "hooks": ["câu mở đầu video gây tò mò, dưới 15 từ"],
 "hashtags": ["#hashtag tiếng Việt không dấu"]}
Tối đa 5 con giáp, 5 chủ đề, 5 câu mở đầu, 8 hashtag."""


def cached_brief(cfg=None, max_age_hours=None):
    """Bản tin trend Claude đã tìm (nếu còn hạn). Không gọi API."""
    try:
        d = json.loads(TREND_FILE.read_text(encoding="utf-8"))
    except Exception:
        return None
    if max_age_hours is None:
        max_age_hours = float(settings(cfg or {}).get("trend_cache_hours") or 12)
    try:
        age = (dt.datetime.now() - dt.datetime.fromisoformat(d["at"])).total_seconds() / 3600
    except Exception:
        return None
    if age > max_age_hours:
        return None
    return d


def _free_signals(report):
    from .knowledge import CHI
    if not report:
        return "(không có)"
    parts = []
    if report.get("chi_rank"):
        parts.append("Con giáp được nhắc nhiều: " + ", ".join(f"{CHI[c]} ({n})" for c, n in report["chi_rank"][:6]))
    if report.get("trends"):
        parts.append("Google Trends: " + "; ".join(report["trends"][:8]))
    if report.get("suggestions"):
        parts.append("Gợi ý tìm kiếm: " + "; ".join(report["suggestions"][:15]))
    if report.get("titles"):
        parts.append("Tiêu đề báo 2 ngày qua:\n- " + "\n- ".join(report["titles"][:20]))
    return "\n".join(parts) or "(không có)"


def _clean_brief(raw):
    from .knowledge import CHI
    names = {c.lower(): c for c in CHI}
    names.update({"tị": "Tỵ", "tí": "Tý"})
    hot = []
    for x in raw.get("hot_chi") or []:
        w = str(x).strip().split()[-1].lower() if str(x).strip() else ""
        if w in names and names[w] not in hot:
            hot.append(names[w])
    topics = []
    for t in (raw.get("topics") or [])[:5]:
        if isinstance(t, dict) and t.get("title"):
            topics.append({k: str(t.get(k, ""))[:200] for k in ("title", "why", "angle")})
    tags = []
    for x in (raw.get("hashtags") or [])[:8]:
        x = re.sub(r"[^\w#]", "", str(x).strip())
        if x:
            tags.append(x if x.startswith("#") else "#" + x)
    return {"summary": str(raw.get("summary", ""))[:500], "hot_chi": hot[:5], "topics": topics,
            "hooks": [str(x)[:120] for x in (raw.get("hooks") or [])[:5] if str(x).strip()], "hashtags": tags}


def find_trends(cfg, report=None, force=False):
    """Claude tìm trend tử vi hôm nay. Dùng lại kết quả cũ nếu còn hạn (trừ khi force=True).
    Trả về dict: at, model, brief{summary, hot_chi, topics, hooks, hashtags}, usd, searches."""
    if not force:
        c = cached_brief(cfg)
        if c:
            log.info("Dùng lại trend Claude đã tìm lúc %s (không tốn thêm tiền).", c["at"][11:16])
            return c
    _check_budget(cfg)
    a = settings(cfg)
    if report is None:
        from . import trends
        try:
            report = trends.gather((cfg.get("trends") or {}).get("queries", ["tử vi"]))
        except Exception as e:
            log.warning("Không lấy được tín hiệu miễn phí: %s", e)
            report = {}
    from .knowledge import day_info
    today = dt.date.today()
    info = day_info(today)
    model = a["trend_model"]
    user = (f"Hôm nay: {info['weekday']} {today.strftime('%d/%m/%Y')}, âm lịch {info['lunar_str']}, "
            f"ngày {info['day_canchi']}, tháng {info['month_canchi']}, năm {info['year_canchi']}.\n\n"
            f"Tín hiệu miễn phí:\n{_free_signals(report)}")
    tools = []
    n_search = int(a.get("max_searches") or 0)
    if a.get("web_search") and n_search > 0:
        tools = [{"type": "web_search_20260318", "name": "web_search", "max_uses": min(n_search, 10),
                  "user_location": {"type": "approximate", "country": "VN", "timezone": "Asia/Ho_Chi_Minh"}}]
    client = _client(cfg)
    messages = [{"role": "user", "content": user}]
    kw = dict(model=model, max_tokens=2500, system=TREND_SYSTEM, messages=messages,
              output_config={"effort": "low"})
    if tools:
        kw["tools"] = tools
    th = _thinking_off(model)
    if th:
        kw["thinking"] = th
    usd, searches, text = 0.0, 0, ""
    try:
        resp = _create(client, **kw)
        for _ in range(3):  # tìm web lâu quá thì Claude tạm dừng (pause_turn) -> gửi lại để làm tiếp
            s = _searches(resp.usage)
            searches += s
            usd += _record("trend", model, resp.usage, s)
            text += _text(resp)
            if resp.stop_reason != "pause_turn":
                break
            messages.append({"role": "assistant", "content": resp.content})
            if getattr(resp, "container", None):
                kw["container"] = resp.container.id
            resp = _create(client, **kw)
        if resp.stop_reason == "refusal":
            raise AgentError("Claude từ chối yêu cầu này.")
        brief = _clean_brief(_extract_json(text))
    except Exception as e:
        raise AgentError(_friendly(e)) from e
    out = {"at": dt.datetime.now().isoformat(timespec="seconds"), "model": model, "brief": brief,
           "usd": round(usd, 5), "vnd": round(usd * USD_VND), "searches": searches}
    DATA.mkdir(parents=True, exist_ok=True)
    TREND_FILE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def brief_note(found):
    """Rút bản tin trend thành vài dòng để đưa vào prompt viết kịch bản."""
    if not found:
        return ""
    b = found.get("brief") or found
    lines = []
    if b.get("summary"):
        lines.append("Tóm tắt: " + b["summary"])
    for t in b.get("topics", [])[:5]:
        lines.append(f"- {t['title']}: {t.get('angle') or t.get('why', '')}")
    if b.get("hooks"):
        lines.append("Câu mở đầu đang ăn khách: " + " | ".join(b["hooks"][:5]))
    if b.get("hashtags"):
        lines.append("Hashtag đang dùng: " + " ".join(b["hashtags"]))
    return "\n".join(lines)


def boost_report(report, found):
    """Cộng điểm cho con giáp Claude thấy đang hot vào bảng xếp hạng miễn phí."""
    from .knowledge import CHI
    if not found:
        return report
    hot = (found.get("brief") or {}).get("hot_chi", [])
    if not hot:
        return report
    score = dict(report.get("chi_rank") or [])
    for k, name in enumerate(hot):
        if name in CHI:
            i = CHI.index(name)
            score[i] = score.get(i, 0) + 10 - k * 2
    report = dict(report)
    report["chi_rank"] = sorted(score.items(), key=lambda x: -x[1])
    return report


# ------------------------------------------------------------------ 2. VIẾT KỊCH BẢN
SCRIPT_SYSTEM = """Bạn là biên kịch chính của một kênh TikTok tử vi tiếng Việt. Nhân vật trong video là "thầy tử vi" hoạt hình:
giọng ấm áp, thân mật, xưng "thầy", gọi người xem là "bạn". Video dọc 9:16, dài 45–75 giây, mục tiêu là giữ người xem tới cuối,
khiến họ bình luận con giáp/năm sinh của mình, lưu và chia sẻ video, theo dõi kênh.

Bạn nhận: (1) DỮ KIỆN do phần mềm tự tính từ lịch âm (ngày, can chi, con giáp hợp/xung, ngày tốt xấu, giờ hoàng đạo, màu, hướng);
(2) BẢN NHÁP kịch bản gồm các "beat" (mỗi beat là một đoạn thầy nói, có "label" hiện trên màn hình);
(3) BẢN TIN TREND hôm nay (nếu có).
Nhiệm vụ: VIẾT LẠI toàn bộ lời thoại cho hấp dẫn, tự nhiên, khác bản nháp, có liên hệ khéo với trend khi hợp lý.

QUY TẮC BẮT BUỘC
1. Giữ nguyên MỌI dữ kiện: ngày tháng, can chi, tên con giáp, danh sách ngày tốt/xấu, giờ hoàng đạo, màu sắc, hướng.
   Không thêm con số, ngày, giờ, phần trăm nào không có trong dữ kiện hoặc bản nháp. Không đổi con giáp may mắn thành con giáp khác.
2. Không khẳng định tuyệt đối, không hứa hẹn tiền bạc/trúng số, không lời khuyên y tế hay đầu tư cụ thể, không hù dọa.
   Đây là nội dung tham khảo, giải trí. Không nhắc tên báo, không chép văn của báo.
3. Giữ đúng số beat và thứ tự beat như bản nháp ("i" từ 0). Không thêm, không bớt beat.
4. Mỗi "text" tối đa 200 ký tự, 1–3 câu ngắn, dễ đọc thành tiếng. Được dùng số và dấu "/" cho ngày tháng.
   Không dùng emoji, hashtag, ngoặc, ký tự "*", "#", "_" trong "text".
5. Beat 0 là câu mở đầu (hook): 3 giây đầu phải khiến người xem dừng lướt. Dùng sự tò mò, gọi tên con giáp, hoặc nối với trend.
   "overlay" là chữ to hiện trên màn hình lúc mở đầu: tối đa 2 dòng (ngăn bằng \\n), mỗi dòng tối đa 16 ký tự, VIẾT HOA.
6. Beat cuối cùng của bản nháp có câu hỏi gợi bình luận: giữ ý đó (hỏi tuổi/năm sinh/con giáp).
7. "caption" là chú thích bài đăng TikTok: tối đa 150 ký tự, có 1 câu hỏi gợi bình luận, có thể có 1 emoji, KHÔNG chứa hashtag.
8. "hashtags": 5–7 hashtag tiếng Việt không dấu, luôn có #tuvi, ưu tiên hashtag đang trend nếu hợp chủ đề.
9. "title": tiêu đề video ngắn gọn, tối đa 70 ký tự.

ĐỊNH DẠNG TRẢ LỜI
Trả về DUY NHẤT một JSON, không giải thích, không markdown:
{"overlay": "3 CON GIÁP\\nGẶP MAY LỚN!",
 "beats": [{"i": 0, "text": "..."}, {"i": 1, "text": "..."}],
 "caption": "...",
 "hashtags": ["#tuvi", "#congiap"],
 "title": "..."}

GỢI Ý GIỌNG VĂN
- Câu đầu nói thẳng lợi ích cho người xem: "Tuổi Ngọ nghe kỹ nhé...", "Có 3 con giáp sắp đón tin vui...".
- Chèn lời hứa giữ chân: "lời dặn quan trọng nhất thầy để cuối video".
- Mỗi beat một ý, câu ngắn, có nhịp. Tránh lặp từ "may mắn" quá nhiều; dùng từ đa dạng: hanh thông, khởi sắc, quý nhân, thuận lợi, êm ấm.
- Với tin cần cẩn trọng: nói nhẹ nhàng, kèm lời khuyên tích cực.
- Nối trend tự nhiên, ví dụ hôm nay nhiều người tìm "ngày đẹp cuối năm" thì gợi ý giờ hoàng đạo cho việc quan trọng; không gượng ép."""

NUM_RE = re.compile(r"\d+")


def _numbers_ok(new, allowed):
    return all(n in allowed for n in NUM_RE.findall(new))


def _clean_text(s, limit):
    s = re.sub(r"[#*_~`\[\]]", "", str(s))
    return re.sub(r"\s+", " ", s).strip()[:limit]


def write_script(script, cfg, style=None):
    """Claude viết lại kịch bản theo trend. Lỗi gì cũng trả về kịch bản gốc."""
    a = settings(cfg)
    model = a["script_model"]
    try:
        _check_budget(cfg)
        if style != "thay" or not script.get("beats"):
            # Kiểu "Vũ trụ" dùng cấu trúc cảnh (scenes): dùng bộ viết lại có sẵn, cùng model, effort thấp.
            from . import llm
            note = brief_note(cached_brief(cfg))
            return llm.polish(script, {"provider": "anthropic", "model": model, "api_key": api_key(cfg),
                                       "effort": "low"}, note, style=style)
        found = cached_brief(cfg, max_age_hours=36)
        note = brief_note(found) or "(hôm nay chưa có bản tin trend)"
        draft = {"kind": script.get("kind"), "title": script.get("title"),
                 "overlay": script["beats"][0].get("overlay", ""),
                 "beats": [{"i": i, "label": b["label"], "text": b["text"]} for i, b in enumerate(script["beats"])],
                 "caption": script.get("caption", ""), "hashtags": script.get("hashtags", [])}
        facts = json.dumps(script.get("facts", {}), ensure_ascii=False, default=str, sort_keys=True)
        system = [
            {"type": "text", "text": SCRIPT_SYSTEM, "cache_control": {"type": "ephemeral"}},
            # bản tin trend giống nhau cho cả lô video trong ngày -> cache luôn phần này
            {"type": "text", "text": "BẢN TIN TREND HÔM NAY:\n" + note, "cache_control": {"type": "ephemeral"}},
        ]
        user = f"DỮ KIỆN:\n{facts}\n\nBẢN NHÁP:\n{json.dumps(draft, ensure_ascii=False)}"
        kw = dict(model=model, max_tokens=2000, system=system, messages=[{"role": "user", "content": user}],
                  output_config={"effort": "low"})
        th = _thinking_off(model)
        if th:
            kw["thinking"] = th
        resp = _create(_client(cfg), **kw)
        _record("script", model, resp.usage)
        if resp.stop_reason == "refusal":
            raise AgentError("Claude từ chối viết kịch bản này")
        if resp.stop_reason == "max_tokens":
            raise AgentError("Kịch bản bị cắt giữa chừng")
        out = _extract_json(_text(resp))
        return _merge(script, out, facts)
    except Exception as e:
        log.warning("Agent Claude viết kịch bản thất bại, dùng kịch bản gốc: %s", _friendly(e))
        return script


def _merge(script, out, facts):
    new = copy.deepcopy(script)
    beats = out.get("beats")
    if not isinstance(beats, list) or len(beats) != len(new["beats"]):
        raise AgentError("Claude trả về sai số đoạn")
    kept = 0
    for b in beats:
        i = int(b.get("i", -1))
        if not 0 <= i < len(new["beats"]):
            continue
        txt = _clean_text(b.get("text", ""), 220)
        old = new["beats"][i]["text"]
        if not txt:
            continue
        if not _numbers_ok(txt, set(NUM_RE.findall(old + " " + facts)) | {"3", "12"}):
            kept += 1  # có số lạ -> giữ câu gốc để không sai dữ kiện
            continue
        new["beats"][i]["text"] = txt
    if kept:
        log.info("Giữ nguyên %d đoạn gốc vì Claude thêm con số không có trong dữ kiện.", kept)
    ov = str(out.get("overlay") or "").strip()
    if ov and new["beats"][0].get("overlay") is not None and _numbers_ok(ov, set(NUM_RE.findall(facts)) | {"3", "12"}):
        lines = [ln.strip()[:18] for ln in ov.replace("\\n", "\n").split("\n") if ln.strip()][:2]
        new["beats"][0]["overlay"] = "\n".join(lines).upper()
    cap = str(out.get("caption") or "").strip()
    if cap:
        new["caption"] = re.sub(r"\s+", " ", re.sub(r"#\w+", "", cap)).strip()[:150]
    tags = []
    for t in out.get("hashtags") or []:
        t = re.sub(r"[^\w#]", "", str(t))
        t = t if t.startswith("#") else "#" + t
        if len(t) > 1 and t not in tags:
            tags.append(t)
    if tags:
        if "#tuvi" not in tags:
            tags.insert(0, "#tuvi")
        new["hashtags"] = tags[:7]
    title = str(out.get("title") or "").strip()
    if title:
        new["title_ai"] = title[:70]
    new["polished_by"] = "agent"
    return new


def test(cfg):
    """Gửi 1 câu rất ngắn bằng model rẻ nhất để thử API key."""
    import time
    t0 = time.time()
    try:
        client = _client(cfg)
        r = _create(client, model="claude-haiku-5-5", max_tokens=40, thinking={"type": "disabled"},
                    messages=[{"role": "user", "content": "Trả lời đúng 3 chữ: Xin chào bạn"}])
        _record("test", "claude-haiku-5-5", r.usage)
        return {"ok": True, "seconds": round(time.time() - t0, 1), "sample": _text(r)[:80]}
    except Exception as e:
        return {"ok": False, "error": _friendly(e)}
