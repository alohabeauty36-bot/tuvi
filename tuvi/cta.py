"""Kêu gọi hành động (CTA) ở cuối mọi video: theo dõi, thả tim, chia sẻ.

Câu đọc lấy từ cài đặt `cta.lines` (hoặc câu riêng của tài khoản), mỗi video chọn ngẫu nhiên một câu
theo mã video nên làm lại vẫn ra cùng câu. Chèn sau khi AI viết lại câu chữ để AI không sửa mất.
"""
import random

DEFAULT_LINES = [
    "Thấy đúng thì thả tim và nhấn theo dõi kênh, {lich} thầy đều xem vận may cho bạn nhé!",
    "Lưu video lại, gửi cho người thân cùng tuổi, và nhấn theo dõi để không bỏ lỡ tử vi {lich} nhé!",
    "Nhấn theo dõi kênh ngay, thầy sẽ báo vận may cho con giáp của bạn {lich}.",
    "Thả một tim để lấy may, chia sẻ cho người mình thương, và theo dõi kênh để xem tiếp {lich} nhé!",
]
DEFAULT_BUTTON = "THEO DÕI"
LABEL = "ĐỪNG QUÊN NHÉ"


def settings(cfg, acc=None):
    c = dict(cfg.get("cta") or {})
    lines = [str(x).strip() for x in (c.get("lines") or []) if str(x).strip()] or DEFAULT_LINES
    own = (acc or {}).get("cta")
    if isinstance(own, str):
        own = own.splitlines()
    own = [str(x).strip() for x in (own or []) if str(x).strip()]
    return {
        "enabled": c.get("enabled", True) is not False,
        "lines": own or lines,
        "button": (str(c.get("button") or "").strip() or DEFAULT_BUTTON).upper(),
    }


def _fill(text, script):
    lich = "mỗi tháng" if script.get("kind") == "thang" else "mỗi ngày"
    try:
        return text.format(lich=lich)
    except (KeyError, IndexError, ValueError):
        return text.replace("{lich}", lich)


def apply(script, cfg, acc=None, channel=""):
    """Thêm đoạn CTA vào cuối kịch bản (cả kiểu Thầy tử vi lẫn Vũ trụ). Trả về kịch bản mới."""
    s = settings(cfg, acc)
    script = dict(script)
    outro = next((sc for sc in script.get("scenes", []) if sc.get("type") == "outro"), None)
    if not s["enabled"]:
        if outro is not None:
            outro["cta"] = ""
        script["cta"] = None
        return script
    line = _fill(random.Random(f"cta-{script.get('key', '')}").choice(s["lines"]), script)
    card = {"button": s["button"], "handle": (channel or "").strip()}
    if script.get("beats"):
        script["beats"] = [b for b in script["beats"] if not b.get("cta")] + [{
            "label": LABEL, "text": line, "tone": "good", "icon": "hoasen", "cta": card,
        }]
    if outro is not None:
        base = outro.get("voice_base", outro.get("voice", ""))
        outro["voice_base"] = base
        outro["voice"] = (base.rstrip() + " " + line).strip()
        outro["cta"] = f"Nhấn {s['button'].lower()} để xem tử vi {_fill('{lich}', script)}"
    script["cta"] = {"text": line, **card}
    return script
