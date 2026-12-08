"""Danh sách tài khoản TikTok (file accounts.yaml). Mỗi tài khoản: 1 Chrome profile riêng, proxy riêng (tùy chọn)."""
import logging
import re
from pathlib import Path

import yaml

log = logging.getLogger(__name__)

CONTENT_TYPES = {"ngay_homnay", "ngay_mai", "tuoi"}


def parse_proxy(s):
    """Nhận các dạng:
       http://user:pass@1.2.3.4:8080   socks5://1.2.3.4:1080   1.2.3.4:8080   1.2.3.4:8080:user:pass
    Trả về dict cho Playwright: {"server", "username", "password"} hoặc None."""
    s = (s or "").strip()
    if not s:
        return None
    m = re.match(r"^(?:(?P<scheme>https?|socks5)://)?(?:(?P<user>[^:@/]+):(?P<pw>[^@/]+)@)?(?P<host>[^:@/]+):(?P<port>\d+)$", s)
    if not m:
        parts = s.split(":")
        if len(parts) == 4 and parts[1].isdigit():
            host, port, user, pw = parts
            return {"server": f"http://{host}:{port}", "username": user, "password": pw}
        raise ValueError(f"Không đọc được proxy: {s}")
    scheme = m.group("scheme") or "http"
    out = {"server": f"{scheme}://{m.group('host')}:{m.group('port')}"}
    if m.group("user"):
        if scheme == "socks5":
            raise ValueError("Chrome không hỗ trợ proxy SOCKS5 có mật khẩu. Hãy dùng proxy HTTP có mật khẩu, "
                             "hoặc SOCKS5 không mật khẩu (xác thực theo IP).")
        out["username"], out["password"] = m.group("user"), m.group("pw")
    return out


def proxy_for_requests(p):
    if not p:
        return None
    server = p["server"]
    if p.get("username"):
        scheme, rest = server.split("://", 1)
        server = f"{scheme}://{p['username']}:{p['password']}@{rest}"
    if server.startswith("socks5://"):
        server = "socks5h://" + server[len("socks5://"):]
    return {"http": server, "https": server}


def load(root: Path, cfg: dict):
    """Đọc accounts.yaml và trộn với giá trị mặc định trong config.yaml."""
    path = root / "accounts.yaml"
    tcfg = cfg.get("tiktok", {}) or {}
    sch = cfg.get("schedule", {}) or {}
    plan = cfg.get("plan", {}) or {}
    defaults = {
        "enabled": True,
        "channel_name": cfg.get("channel_name", ""),
        "proxy": "",
        "golden_hours": sch.get("golden_hours", ["06:45", "11:45", "19:30", "21:15"]),
        "content": [k for k, on in (("ngay_homnay", plan.get("day_today", True)),
                                     ("ngay_mai", plan.get("day_tomorrow", True)),
                                     ("tuoi", int(plan.get("trending_tuoi", 0)) > 0)) if on],
        "tuoi_count": int(plan.get("trending_tuoi", 2)),
        "voice": (cfg.get("tts", {}) or {}).get("voice", ""),
        "style": (cfg.get("video", {}) or {}).get("style", "thay"),
        "mode": tcfg.get("mode", "post"),
        "ai_label": tcfg.get("ai_label", True),
        "headless": tcfg.get("headless", False),
    }
    if path.exists():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        raw = data.get("accounts") or []
    else:  # chưa có danh sách: dùng 1 tài khoản như bản cũ
        raw = [{"name": "kenh1", "profile_dir": tcfg.get("profile_dir", "chrome_profiles/tiktok_main")}]
    accounts, seen = [], set()
    for i, a in enumerate(raw):
        a = {**defaults, **{k: v for k, v in (a or {}).items() if v is not None}}
        name = str(a.get("name") or f"kenh{i + 1}").strip()
        if not re.match(r"^[A-Za-z0-9_\-]+$", name):
            raise ValueError(f"Tên tài khoản '{name}' chỉ được dùng chữ không dấu, số, _ hoặc -")
        if name in seen:
            raise ValueError(f"Tên tài khoản bị trùng: {name}")
        seen.add(name)
        a["name"] = name
        a["profile_dir"] = str(root / a.get("profile_dir", f"chrome_profiles/{name}"))
        a["proxy_cfg"] = parse_proxy(a.get("proxy"))
        a["content"] = [c for c in (a.get("content") or []) if c in CONTENT_TYPES]
        # YAML đọc 06:45 (không có ngoặc kép) thành số phút 405 -> đổi lại thành "06:45"
        a["golden_hours"] = [f"{h // 60:02d}:{h % 60:02d}" if isinstance(h, int) else str(h).strip()
                             for h in a.get("golden_hours") or []]
        accounts.append(a)
    return accounts


def logged_in(acc):
    return (Path(acc["profile_dir"]) / "Default").exists()


def find(accounts, name):
    for a in accounts:
        if a["name"] == name:
            return a
    raise SystemExit(f"Không có tài khoản tên '{name}'. Các tài khoản: {', '.join(a['name'] for a in accounts)}")
