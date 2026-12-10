"""Điện thoại Android tự đăng TikTok (app AppTuVi Phone), nói chuyện với máy tính qua Telegram.

Cách hoạt động:
- Tài khoản có `device: phone` thì tới giờ vàng máy tính KHÔNG mở Chrome, mà dùng bot Telegram của máy tính
  gửi sang bot của điện thoại: 1 tin "#tuvi {thông tin đăng}" + 1 file video có chú thích "#tuvi {"t":"file","id":..}".
  Hai bot phải bật "Bot-to-Bot Communication" trong @BotFather (Bot API 10.0).
- Điện thoại tự đăng rồi nhắn lại bot máy tính: ack (đã nhận), result (đăng xong/lỗi), stats (số liệu kênh),
  hello (còn sống). PhoneWatcher (web/server.py) đọc các tin đó bằng getUpdates và cập nhật hàng đợi + báo cáo.
- Bot điện thoại chỉ tải được file tối đa 20 MB, nên video lớn hơn được nén lại trước khi gửi.
"""
import datetime as dt
import json
import logging
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import requests

from . import telegram

log = logging.getLogger(__name__)

TAG = "#tuvi"
MAX_BYTES = 19 * 1024 * 1024   # bot điện thoại tải được tối đa 20 MB
DEFAULTS = {"enabled": False, "bot_username": "", "result_timeout_hours": 3}
LOCK = threading.Lock()


def settings(cfg):
    s = {**DEFAULTS, **((cfg or {}).get("phone") or {})}
    s["bot_username"] = str(s.get("bot_username") or "").strip().lstrip("@")
    return s


def token(cfg):
    from . import report
    return str(report.settings(cfg).get("bot_token") or "").strip()


def ready(cfg):
    s = settings(cfg)
    return bool(s["enabled"] and s["bot_username"] and token(cfg))


def is_phone(acc):
    return (acc or {}).get("device") == "phone"


# ------------------------------------------------------------------ gửi sang điện thoại
def _send_text(cfg, data):
    telegram._call(token(cfg), "sendMessage", chat_id="@" + settings(cfg)["bot_username"],
                   text=f"{TAG} {json.dumps(data, ensure_ascii=False)}")


def _send_file(cfg, path, vid):
    tok = token(cfg)
    url = telegram.API.format(token=tok, method="sendDocument")
    cap = f'{TAG} {json.dumps({"t": "file", "id": vid})}'
    try:
        with open(path, "rb") as f:
            r = requests.post(url, data={"chat_id": "@" + settings(cfg)["bot_username"], "caption": cap},
                              files={"document": (f"tuvi_{vid}.mp4", f, "video/mp4")}, timeout=300)
    except requests.RequestException as e:
        raise telegram.TelegramError(f"Không gửi được video qua Telegram: {str(e).replace(tok, '***')[:150]}")
    d = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    if not d.get("ok"):
        desc = str(d.get("description") or r.text[:150])
        if "bot" in desc.lower() and ("can't" in desc.lower() or "forbidden" in desc.lower()):
            desc += " (Hãy bật Bot-to-Bot Communication cho cả 2 bot trong @BotFather.)"
        raise telegram.TelegramError(f"Telegram không nhận video: {desc}")


def _shrink(path):
    """Nén video xuống dưới 19 MB (bot điện thoại không tải được file lớn hơn 20 MB)."""
    from .render import ffmpeg_exe
    size = Path(path).stat().st_size
    if size <= MAX_BYTES:
        return path, None
    try:
        out = subprocess.run([ffmpeg_exe(), "-i", str(path)], capture_output=True, text=True, timeout=60).stderr
        import re
        m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
        dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 90.0
    except Exception:
        dur = 90.0
    kbps = max(400, int(MAX_BYTES * 8 / 1024 / max(dur, 1) * 0.9) - 128)
    tmp = Path(tempfile.gettempdir()) / f"tuvi_phone_{Path(path).stem}.mp4"
    cmd = [ffmpeg_exe(), "-y", "-i", str(path), "-c:v", "libx264", "-preset", "veryfast", "-b:v", f"{kbps}k",
           "-maxrate", f"{kbps}k", "-bufsize", f"{kbps * 2}k", "-c:a", "aac", "-b:a", "128k",
           "-movflags", "+faststart", str(tmp)]
    subprocess.run(cmd, capture_output=True, timeout=900, check=True)
    log.info("Đã nén video %s từ %.1f MB xuống %.1f MB để gửi sang điện thoại.", Path(path).name,
             size / 1048576, tmp.stat().st_size / 1048576)
    return tmp, tmp


def _account_info(acc):
    from . import core
    tk = core.account_state(acc["name"]).get("tiktok") or {}
    handle = str(acc.get("channel_name") or "").strip()
    if handle and not handle.startswith("@"):
        handle = ""   # ô Tên kênh không phải @id thì không dùng để đổi tài khoản
    if not handle and tk.get("unique_id"):
        handle = "@" + tk["unique_id"]
    return {"name": acc["name"], "handle": handle, "nickname": tk.get("nickname", "")}


def caption_text(row):
    tags = json.loads(row["hashtags"] or "[]")
    cap = str(row["caption"] or "").strip()
    extra = " ".join(t if str(t).startswith("#") else f"#{t}" for t in tags if t and f"#{str(t).lstrip('#')}" not in cap)
    return (cap + (" " + extra if extra else "")).strip()[:2000]


def send_job(cfg, st, row, acc):
    """Gửi 1 video sang điện thoại để đăng ngay. Trả về (ok, lời nhắn)."""
    if not ready(cfg):
        return False, "Chưa cài điện thoại: bật mục Điện thoại Android và nhập tên bot điện thoại trong Cài đặt."
    path = Path(row["path"])
    if not path.exists():
        st.mark(row["id"], "failed", "Không thấy file video")
        return False, "Không thấy file video"
    info = _account_info(acc)
    now = dt.datetime.now()
    try:
        exp = dt.datetime.fromisoformat(row["expires_at"]) if row["expires_at"] else now + dt.timedelta(hours=6)
    except ValueError:
        exp = now + dt.timedelta(hours=6)
    exp = max(exp, now + dt.timedelta(hours=1))
    job = {"t": "job", "id": row["id"], "account": acc["name"], "handle": info["handle"], "nickname": info["nickname"],
           "caption": caption_text(row), "title": row["title"], "post_at": int(now.timestamp()),
           "expires_at": int(exp.timestamp())}
    tmp = None
    with LOCK:
        try:
            st.mark(row["id"], "posting")
            send_path, tmp = _shrink(path)
            _send_text(cfg, job)
            _send_file(cfg, send_path, row["id"])
        except Exception as e:
            msg = str(e)[:300]
            log.warning("[%s] Không gửi được video sang điện thoại: %s", acc["name"], msg)
            st.mark(row["id"], "failed", msg)
            return False, msg
        finally:
            if tmp:
                Path(tmp).unlink(missing_ok=True)
    _set_sent(row["id"])
    log.info("[%s] Đã gửi video '%s' sang điện thoại để đăng.", acc["name"], row["title"])
    return True, "Đã gửi sang điện thoại"


def _set_sent(vid):
    from . import core
    core.update_state(lambda x: x.setdefault("phone_sent", {}).update({str(vid): dt.datetime.now().isoformat(timespec="seconds")}))


def ping(cfg):
    """Gửi thử: hỏi thăm điện thoại và gửi danh sách tài khoản đăng bằng điện thoại."""
    from . import core
    accs = [_account_info(a) for a in core.get_accounts(cfg) if is_phone(a)]
    _send_text(cfg, {"t": "accounts", "items": accs})
    _send_text(cfg, {"t": "ping"})
    return accs


def request_stats(cfg):
    _send_text(cfg, {"t": "stats_request"})


# ------------------------------------------------------------------ nhận từ điện thoại
def handle_update(cfg, st, u):
    """Xử lý 1 tin bot máy tính nhận được. Trả về True nếu là tin của điện thoại."""
    m = u.get("message") or {}
    frm = m.get("from") or {}
    s = settings(cfg)
    if not (frm.get("is_bot") and s["bot_username"] and str(frm.get("username", "")).lower() == s["bot_username"].lower()):
        return False
    text = str(m.get("text") or "").strip()
    if not text.startswith(TAG):
        return True
    try:
        d = json.loads(text[len(TAG):].strip())
    except ValueError:
        return True
    _seen()
    t = d.get("t")
    if t == "result":
        _on_result(cfg, st, d)
    elif t == "stats":
        _on_stats(cfg, d)
    elif t == "ack":
        log.info("Điện thoại đã nhận video #%s.", d.get("id"))
    elif t == "hello":
        from . import core
        core.update_state(lambda x: x.update(phone={**(x.get("phone") or {}), "version": d.get("version"),
                                                     "queue": d.get("queue"), "paused": d.get("paused"),
                                                     "tiktok": d.get("tiktok"), "ai_usd": d.get("ai_usd")}))
    return True


def _seen():
    from . import core
    core.update_state(lambda x: x.update(phone={**(x.get("phone") or {}),
                                                 "last_seen": dt.datetime.now().isoformat(timespec="seconds")}))


def _on_result(cfg, st, d):
    from . import core
    try:
        vid = int(d.get("id"))
    except (TypeError, ValueError):
        return
    row = st.get(vid)
    if not row:
        return
    ok = bool(d.get("ok"))
    if ok:
        st.mark(vid, "posted")
        core.set_account_state(row["account"], last_post=dt.datetime.now().isoformat(timespec="seconds"))
        log.info("[%s] ĐÃ ĐĂNG (điện thoại): %s", row["account"], row["title"])
    else:
        st.mark(vid, "failed", "Điện thoại: " + str(d.get("msg") or "lỗi không rõ")[:300])
        log.warning("[%s] Điện thoại đăng lỗi: %s", row["account"], d.get("msg"))
    st.db.execute("UPDATE slots SET status=? WHERE video_id=? AND status='sent'", ("posted" if ok else "failed", vid))
    st.db.commit()
    core.update_state(lambda x: (x.get("phone_sent") or {}).pop(str(vid), None))


def _on_stats(cfg, d):
    from . import core, report
    name = str(d.get("account") or "")
    if not name or d.get("followers") is None:
        return
    prev = core.account_state(name).get("tiktok") or {}
    info = {**prev, "followers": d.get("followers"), "following": d.get("following", prev.get("following")),
            "likes": d.get("likes", prev.get("likes")), "updated_at": dt.datetime.now().isoformat(timespec="seconds")}
    if d.get("handle") and not info.get("unique_id"):
        info["unique_id"] = str(d["handle"]).lstrip("@")
    core.set_account_state(name, tiktok=info)
    report.record_snapshot(name, info, cfg)
    log.info("[%s] Số liệu từ điện thoại: %s follower, %s lượt thích.", name, d.get("followers"), d.get("likes"))


def check_timeouts(cfg, st):
    """Video đã gửi sang điện thoại quá lâu không có kết quả -> đánh dấu lỗi và báo."""
    from . import core, report
    hours = float(settings(cfg).get("result_timeout_hours") or 3)
    sent = core.load_state().get("phone_sent") or {}
    now = dt.datetime.now()
    for vid, at in list(sent.items()):
        try:
            late = now - dt.datetime.fromisoformat(at) > dt.timedelta(hours=hours)
        except ValueError:
            late = True
        if not late:
            continue
        row = st.get(int(vid))
        core.update_state(lambda x, v=vid: (x.get("phone_sent") or {}).pop(v, None))
        if row and row["status"] == "posting":
            msg = f"Điện thoại không báo kết quả sau {hours:g} giờ (điện thoại tắt, mất mạng hoặc tắt Trợ năng?)"
            st.mark(int(vid), "failed", msg)
            st.db.execute("UPDATE slots SET status='failed' WHERE video_id=? AND status='sent'", (int(vid),))
            st.db.commit()
            report.notify(cfg, f"⚠️ <b>{report.esc(row['account'])}</b>: {report.esc(msg)}\n{report.esc(row['title'])}")


class PhoneWatcher:
    """Luồng nền: đọc tin điện thoại gửi về bot máy tính (getUpdates, chờ dài 25 giây)."""

    def __init__(self):
        self.last_error = None
        self.offset = 0

    def loop(self):
        from . import core
        st = None
        last_check = 0
        while True:
            try:
                c = core.load_cfg()
                if not ready(c):
                    telegram.POLLING = False
                    time.sleep(20)
                    continue
                st = st or core.get_store(c)
                telegram.POLLING = True
                ups = telegram._call(token(c), "getUpdates", offset=self.offset, timeout=25,
                                     allowed_updates=["message", "channel_post", "my_chat_member"],
                                     _timeout=40) or []
                for u in ups:
                    self.offset = max(self.offset, int(u.get("update_id", 0)) + 1)
                    telegram.remember_chat(u)
                    try:
                        handle_update(c, st, u)
                    except Exception:
                        log.exception("Lỗi khi đọc tin từ điện thoại")
                if time.time() - last_check > 300:
                    last_check = time.time()
                    check_timeouts(c, st)
                self.last_error = None
            except Exception as e:
                self.last_error = str(e)
                log.debug("PhoneWatcher: %s", e)
                time.sleep(15)


WATCHER = PhoneWatcher()
