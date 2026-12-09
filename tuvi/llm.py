"""Tùy chọn: dùng AI (Gemini / OpenAI / Claude) viết lại câu chữ cho tự nhiên, đa dạng hơn.

AI chỉ được sửa câu chữ; ngày tháng, can chi, ngày tốt xấu do phần mềm tính sẵn nên không bị bịa.
Lỗi gì cũng quay về kịch bản gốc.
"""
import copy
import json
import logging
import os
import re

import time

import requests

log = logging.getLogger(__name__)

# Model Claude cho việc viết lại câu chữ. Việc này đơn giản (sửa lời, giữ dữ kiện) nên dùng effort "low":
# nhanh, ít token mà câu tiếng Việt vẫn tự nhiên.
CLAUDE_MODELS = [
    {"id": "claude-sonnet-5-5", "name": "Claude Sonnet 5.5", "tag": "Khuyên dùng",
     "desc": "Câu tiếng Việt tự nhiên, nhanh, giá vừa phải ($2 / $10 mỗi triệu token)."},
    {"id": "claude-haiku-5-5", "name": "Claude Haiku 5.5", "tag": "Tiết kiệm",
     "desc": "Rẻ và nhanh nhất, câu chữ đơn giản hơn. Hợp khi làm rất nhiều video."},
    {"id": "claude-opus-5-5", "name": "Claude Opus 5.5", "tag": "Cao cấp",
     "desc": "Viết trau chuốt nhất nhưng giá gấp đôi Sonnet và chậm hơn ($4 / $20)."},
]
CLAUDE_DEFAULT = "claude-sonnet-5-5"
DEFAULT_MODEL = {"anthropic": CLAUDE_DEFAULT, "gemini": "gemini-2.5-flash", "openai": "gpt-4o-mini"}

EDITABLE = {
    "intro": ["voice"],
    "cards": ["voice"],
    "quote": ["quote", "body", "voice"],
    "aspect": ["body", "voice"],
    "ranking": ["voice"],
    "hours": ["voice"],
    "calendar": ["voice"],
    "luck": ["voice"],
    "outro": ["voice"],
}
LIMITS = {"beat": 200, "quote": 48, "body": 170, "voice": 420, "note": 42, "caption": 150}

PROMPT = """Bạn là biên tập viên kênh TikTok tử vi tiếng Việt. Hãy VIẾT LẠI câu chữ trong kịch bản video dưới đây
cho tự nhiên, cuốn hút, giọng ấm áp, khác cách diễn đạt mẫu, nhưng:
- GIỮ NGUYÊN mọi dữ kiện: ngày tháng, can chi, tên con giáp, danh sách ngày tốt/xấu, giờ hoàng đạo, màu sắc, hướng.
- Không khẳng định tuyệt đối, không hứa hẹn tiền bạc, không lời khuyên y tế cụ thể. Đây là nội dung tham khảo, giải trí.
- Không sao chép văn của báo chí. Viết nguyên bản.
- "voice" là lời đọc (đọc thành tiếng): câu ngắn, dễ nghe, KHÔNG dùng ký tự "/", "–", ngoặc, emoji, hashtag. Số đọc tự nhiên.
- "quote" tối đa {quote} ký tự, có thể xuống dòng bằng \\n, đặt trong ngoặc kép “ ”.
- "beats" là lời thầy tử vi nói (vừa đọc vừa hiện phụ đề): giữ nguyên "label", mỗi "text" tối đa {beat} ký tự, giọng thân mật, xưng "thầy", gọi người xem là "bạn". Được dùng số và dấu "/" cho ngày tháng.
- "body" tối đa {body} ký tự. "voice" tối đa {voice} ký tự. "note" tối đa {note} ký tự. "caption" tối đa {caption} ký tự, có 1 câu hỏi gợi bình luận.
Dữ kiện: {facts}
Chủ đề đang được quan tâm hôm nay (chỉ để tham khảo giọng điệu): {trend}
Trả về DUY NHẤT một JSON cùng cấu trúc như đầu vào (cùng số phần tử, cùng "i"), chỉ chứa các trường được phép sửa.
Đầu vào:
{payload}"""


def _payload(script, style=None):
    """Chỉ gửi phần mà kiểu video thật sự dùng: kiểu Thầy tử vi chỉ đọc "beats", kiểu Vũ trụ chỉ dùng "scenes".
    Gửi ít hơn = AI trả lời nhanh hơn, tốn ít token hơn."""
    if style == "thay" and script.get("beats"):
        return {"caption": script["caption"],
                "beats": [{"i": i, "label": b["label"], "text": b["text"]} for i, b in enumerate(script["beats"])]}
    items = []
    for i, sc in enumerate(script["scenes"]):
        d = {"i": i, "type": sc["type"]}
        for k in EDITABLE.get(sc["type"], []):
            d[k] = sc.get(k, "")
        if sc["type"] == "ranking":
            d["notes"] = [it["note"] for it in sc["items"]]
        items.append(d)
    return {"caption": script["caption"], "scenes": items}


def _extract_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("Không thấy JSON trong trả lời của AI")
    return json.loads(m.group(0))


def _call(cfg, prompt):
    provider = cfg.get("provider", "none")
    key = os.environ.get(cfg.get("api_key_env") or "", "") or cfg.get("api_key", "")
    model = cfg.get("model")
    timeout = 90
    if provider == "gemini":
        model = model or "gemini-2.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        r = requests.post(url, json={"contents": [{"parts": [{"text": prompt}]}],
                                     "generationConfig": {"temperature": 0.9, "responseMimeType": "application/json"}},
                          timeout=timeout)
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]
    if provider == "openai":
        model = model or "gpt-4o-mini"
        r = requests.post("https://api.openai.com/v1/chat/completions",
                          headers={"Authorization": f"Bearer {key}"},
                          json={"model": model, "temperature": 0.9, "response_format": {"type": "json_object"},
                                "messages": [{"role": "user", "content": prompt}]}, timeout=timeout)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
    if provider == "anthropic":
        return _call_claude(key, model or CLAUDE_DEFAULT, prompt, cfg.get("effort") or "low", timeout)
    raise ValueError(f"provider không hỗ trợ: {provider}")


class LLMError(Exception):
    pass


def _claude_error(r):
    try:
        e = r.json().get("error", {})
        msg, typ = e.get("message", ""), e.get("type", "")
    except Exception:
        msg, typ = r.text[:200], ""
    hint = {401: "API key Claude không đúng hoặc đã bị thu hồi.",
            403: "API key không có quyền dùng model này.",
            404: "Không có model này. Chọn lại model trong Cài đặt.",
            429: "Vượt giới hạn gọi API hoặc tài khoản hết tiền. Kiểm tra trên console.anthropic.com.",
            529: "Máy chủ Claude đang quá tải, thử lại sau."}.get(r.status_code, "")
    return LLMError(f"{hint or 'Claude báo lỗi'} (mã {r.status_code}{', ' + typ if typ else ''}: {msg[:160]})")


def _call_claude(key, model, prompt, effort="low", timeout=90):
    if not key:
        raise LLMError("Chưa nhập API key của Claude.")
    body = {"model": model, "max_tokens": 6000, "messages": [{"role": "user", "content": prompt}]}
    if effort:
        body["output_config"] = {"effort": effort}
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    for attempt in range(3):
        r = requests.post("https://api.anthropic.com/v1/messages", headers=headers, json=body, timeout=timeout)
        if r.status_code == 400 and "output_config" in body and ("output_config" in r.text or "effort" in r.text):
            body.pop("output_config")  # model cũ không nhận effort -> gửi lại không có
            continue
        if r.status_code in (429, 500, 502, 503, 529) and attempt < 2:
            time.sleep(4 * (attempt + 1))
            continue
        if not r.ok:
            raise _claude_error(r)
        data = r.json()
        u = data.get("usage") or {}
        log.info("Claude %s viết lại xong (%s token vào, %s token ra)", model, u.get("input_tokens"),
                 u.get("output_tokens"))
        return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    raise _claude_error(r)


def test(cfg):
    """Thử kết nối AI bằng một câu rất ngắn. Trả về {ok, model, seconds} hoặc {ok: False, error}."""
    t0 = time.time()
    provider = cfg.get("provider", "none")
    try:
        txt = _call(cfg, 'Viết lại cho tự nhiên rồi trả về DUY NHẤT JSON {"text": "..."}: "Chúc bạn một ngày bình an."')
        out = _extract_json(txt)
        return {"ok": True, "model": cfg.get("model") or DEFAULT_MODEL.get(provider, ""),
                "seconds": round(time.time() - t0, 1), "sample": str(out.get("text", ""))[:120]}
    except Exception as e:
        return {"ok": False, "error": str(e)[:300]}


def _clean_voice(s):
    s = re.sub(r"[#*_~`\[\]()]", "", s)
    s = s.replace("–", ", ").replace("/", " ")
    return re.sub(r"\s+", " ", s).strip()


def polish(script, cfg, trend_note="", style=None):
    if not cfg or cfg.get("provider", "none") in ("none", "", None):
        return script
    try:
        payload = _payload(script, style)
        prompt = PROMPT.format(**LIMITS, facts=json.dumps(script.get("facts", {}), ensure_ascii=False, default=str),
                               trend=trend_note or "(không có)",
                               payload=json.dumps(payload, ensure_ascii=False))
        out = _extract_json(_call(cfg, prompt))
        new = copy.deepcopy(script)
        scenes = out.get("scenes", []) if "scenes" in payload else []
        if "scenes" in payload and len(scenes) != len(new["scenes"]):
            raise ValueError("AI trả về sai số cảnh")
        for sc_new in scenes:
            i = int(sc_new["i"])
            sc = new["scenes"][i]
            for k in EDITABLE.get(sc["type"], []):
                v = sc_new.get(k)
                if isinstance(v, str) and v.strip():
                    v = v.strip()[: LIMITS.get(k, 300)]
                    sc[k] = _clean_voice(v) if k == "voice" else v
            if sc["type"] == "ranking" and isinstance(sc_new.get("notes"), list):
                for it, n in zip(sc["items"], sc_new["notes"]):
                    if isinstance(n, str) and n.strip():
                        it["note"] = n.strip()[: LIMITS["note"]]
        if new.get("beats") and isinstance(out.get("beats"), list) and len(out["beats"]) == len(new["beats"]):
            for b_new in out["beats"]:
                txt = b_new.get("text")
                if isinstance(txt, str) and txt.strip():
                    txt = re.sub(r"[#*_~`\[\]]", "", txt)
                    new["beats"][int(b_new["i"])]["text"] = re.sub(r"\s+", " ", txt).strip()[: LIMITS["beat"]]
        cap = out.get("caption")
        if isinstance(cap, str) and cap.strip():
            new["caption"] = cap.strip()[: LIMITS["caption"]]
        new["polished_by"] = cfg.get("provider")
        return new
    except Exception as e:
        log.warning("AI viết lại thất bại, dùng kịch bản gốc: %s", e)
        return script
