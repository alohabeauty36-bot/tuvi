"""Báo cáo công việc hằng ngày qua Telegram + theo dõi tăng trưởng từng kênh TikTok.

- Mỗi lần lấy thông tin kênh (đăng nhập, bấm "Lấy thông tin", hoặc trước giờ gửi báo cáo) phần mềm lưu
  một bản số liệu vào bảng channel_stats (mỗi ngày một dòng cho mỗi tài khoản).
- Tới giờ `telegram.report_at`, ReportWatcher (web/server.py) gọi maybe_send(): cập nhật số liệu kênh,
  dựng báo cáo, gửi Telegram. Mỗi ngày gửi một lần (nhớ trong data/state.json).
"""
import datetime as dt
import html
import logging
import sqlite3
import threading

from . import telegram

log = logging.getLogger(__name__)

DEFAULTS = {"enabled": False, "bot_token": "", "chat_id": "", "report_at": "22:30", "refresh_stats": True,
            "notify_errors": True, "follower_goal": 1000}

SCHEMA = """CREATE TABLE IF NOT EXISTS channel_stats (
    day TEXT, account TEXT, handle TEXT, followers INTEGER, following INTEGER, likes INTEGER,
    videos INTEGER, views INTEGER, views_videos INTEGER, checked_at TEXT,
    PRIMARY KEY (day, account)
)"""

SEND_LOCK = threading.Lock()


def settings(cfg):
    return {**DEFAULTS, **((cfg or {}).get("telegram") or {})}


def ready(cfg):
    s = settings(cfg)
    return bool(s["enabled"] and str(s["bot_token"]).strip() and str(s["chat_id"]).strip())


def _db(cfg=None):
    from . import core
    cfg = cfg or core.load_cfg()
    db = sqlite3.connect(str(core.ROOT / cfg.get("database", "data/apptuvi.db")), timeout=30)
    db.row_factory = sqlite3.Row
    db.execute(SCHEMA)
    return db


# ------------------------------------------------------------------ số liệu kênh
def record_snapshot(name, info, cfg=None):
    """Lưu số liệu kênh của hôm nay (gọi mỗi khi lấy được thông tin kênh)."""
    if not info or info.get("followers") is None:
        return
    try:
        db = _db(cfg)
        with db:
            db.execute("INSERT OR REPLACE INTO channel_stats VALUES (?,?,?,?,?,?,?,?,?,?)",
                       (dt.date.today().isoformat(), name, info.get("unique_id", ""), info.get("followers"),
                        info.get("following"), info.get("likes"), info.get("videos"), info.get("views"),
                        info.get("views_videos"), dt.datetime.now().isoformat(timespec="seconds")))
        db.close()
    except Exception as e:
        log.warning("[%s] Không lưu được số liệu kênh: %s", name, e)


def history(cfg=None, days=30):
    """{tài khoản: [dòng số liệu theo ngày, cũ trước]} trong `days` ngày gần nhất."""
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    db = _db(cfg)
    rows = db.execute("SELECT * FROM channel_stats WHERE day >= ? ORDER BY day", (since,)).fetchall()
    db.close()
    out = {}
    for r in rows:
        out.setdefault(r["account"], []).append(dict(r))
    return out


def growth(rows, goal=1000):
    """Tóm tắt tăng trưởng từ danh sách số liệu (cũ trước): hiện tại, thay đổi 1 ngày / 7 ngày, dự báo."""
    if not rows:
        return None
    cur = rows[-1]
    today = dt.date.fromisoformat(cur["day"])

    def before(n):
        lim = (today - dt.timedelta(days=n)).isoformat()
        older = [r for r in rows if r["day"] <= lim]
        return older[-1] if older else None

    def diff(a, b, k):
        return None if not b or a.get(k) is None or b.get(k) is None else a[k] - b[k]

    d1, d7 = before(1), before(7)
    first = d7 or (rows[0] if rows[0] is not cur else None)
    rate = None
    if first and first.get("followers") is not None and cur.get("followers") is not None:
        span = (today - dt.date.fromisoformat(first["day"])).days
        if span > 0:
            rate = (cur["followers"] - first["followers"]) / span
    f = cur.get("followers") or 0
    eta = None
    if goal and f < goal and rate and rate > 0:
        eta = int(-(-(goal - f) // rate))
    return {"account": cur["account"], "handle": cur.get("handle"), "day": cur["day"],
            "followers": cur.get("followers"), "likes": cur.get("likes"), "videos": cur.get("videos"),
            "views": cur.get("views"), "views_videos": cur.get("views_videos"),
            "followers_1d": diff(cur, d1, "followers"), "followers_7d": diff(cur, d7, "followers"),
            "likes_1d": diff(cur, d1, "likes"), "views_1d": diff(cur, d1, "views"),
            "rate_per_day": round(rate, 1) if rate is not None else None,
            "goal": goal, "goal_pct": min(100, round(f * 100 / goal)) if goal else None, "eta_days": eta,
            "series": [{"day": r["day"], "followers": r.get("followers"), "views": r.get("views")} for r in rows]}


def refresh_all(cfg):
    """Lấy số liệu mới cho mọi tài khoản đang bật, đã đăng nhập và không bận. Trả về danh sách lỗi."""
    from . import core
    errs = []
    for acc in core.get_accounts(cfg):
        if not acc["enabled"] or acc.get("device") == "phone" or not core.is_logged_in(acc):
            continue  # kênh đăng bằng điện thoại: điện thoại tự gửi số liệu về
        if core.account_busy(acc["name"]):
            errs.append(f"{acc['name']}: Chrome đang bận, dùng số liệu cũ")
            continue
        if not core.BROWSER_LOCK.acquire(timeout=900):
            errs.append(f"{acc['name']}: đang đăng video quá lâu, dùng số liệu cũ")
            continue
        try:
            core.refresh_profile(acc)
        except Exception as e:
            errs.append(f"{acc['name']}: {str(e)[:120]}")
        finally:
            core.BROWSER_LOCK.release()
    return errs


# ------------------------------------------------------------------ dựng báo cáo
WD = ["Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu", "Thứ Bảy", "Chủ Nhật"]
SLOT_TXT = {"posted": "đã đăng", "sent": "đã gửi sang điện thoại", "failed": "lỗi", "missed": "bỏ lỡ", "empty": "không có video", "skipped": "đang tắt đăng"}


def _n(v):
    return "?" if v is None else f"{v:,}".replace(",", ".")


def _k(v):
    if v is None:
        return "?"
    if v >= 1_000_000:
        return f"{v / 1e6:.1f}".replace(".", ",").replace(",0", "") + "Tr"
    if v >= 10_000:
        return f"{round(v / 1000)}K"
    return _n(v)


def _d(v):
    return "" if v is None else (f"+{_n(v)}" if v > 0 else ("±0" if v == 0 else f"-{_n(-v)}"))


def _bar(pct, width=10):
    k = max(0, min(width, round((pct or 0) * width / 100)))
    return "▰" * k + "▱" * (width - k)


def _log_errors(root, day):
    """Số dòng lỗi trong nhật ký hôm nay và vài lỗi gần nhất (bỏ phần traceback)."""
    p = root / "logs" / "apptuvi.log"
    n, last = 0, []
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            for line in f:
                if line.startswith(day) and " ERROR " in line[:40]:
                    n += 1
                    last.append(line[20:].split(": ", 1)[-1].strip()[:160])
    except FileNotFoundError:
        pass
    return n, last[-3:]


def _ai_cost(state_get):
    """Chi phí Agent Claude: cả tháng và phần tăng từ lần báo cáo trước."""
    from . import agent
    u = agent.usage_summary()
    prev = state_get("report_ai") or {}
    since = u["usd"] - float(prev.get("usd", 0)) if prev.get("month") == u["month"] else u["usd"]
    return u, max(0.0, since)


def build(cfg, st, day=None, refresh_errs=None):
    """Trả về (chữ HTML để gửi Telegram, dữ liệu thô)."""
    from . import agent, core
    day = day or dt.date.today()
    dk = day.isoformat()
    s = settings(cfg)
    goal = int(s.get("follower_goal") or 0)
    state = core.load_state()
    q = lambda sql, *a: st.db.execute(sql, a).fetchone()[0]  # noqa: E731
    made = q("SELECT COUNT(*) FROM videos WHERE substr(created_at,1,10)=?", dk)
    posted = q("SELECT COUNT(*) FROM videos WHERE status='posted' AND substr(posted_at,1,10)=?", dk)
    ready_n = q("SELECT COUNT(*) FROM videos WHERE status='ready'")
    accs = [a for a in core.get_accounts(cfg) if a["enabled"]]
    hist = history(cfg, days=40)

    L = [f"📊 <b>Báo cáo AppTuVi</b> · {WD[day.weekday()]} {day.strftime('%d/%m/%Y')}"]
    if not state.get("autorun"):
        L.append("⏸ Chế độ tự động đang <b>TẮT</b>: phần mềm không tự làm và đăng video.")
    if not cfg.get("tiktok", {}).get("enabled", True):
        L.append("⏸ Đăng TikTok đang tắt trong Cài đặt.")
    L += ["", "🎬 <b>Công việc hôm nay</b>",
          f"Làm {made} video · đăng {posted} · còn chờ đăng {ready_n}"]

    problems = []
    for a in accs:
        rows = st.db.execute("SELECT s.time, s.status, s.note, v.error FROM slots s LEFT JOIN videos v ON v.id=s.video_id "
                             "WHERE s.day=? AND s.account=? ORDER BY s.time", (dk, a["name"])).fetchall()
        cnt = {}
        for r in rows:
            cnt[r["status"]] = cnt.get(r["status"], 0) + 1
            if r["status"] == "failed":
                problems.append(f"{a['name']} {r['time']}: đăng lỗi – {(r['error'] or 'không rõ lý do')[:140]}")
            elif r["status"] in ("missed", "empty"):
                problems.append(f"{a['name']} {r['time']}: {SLOT_TXT[r['status']]}")
        plan = len(a["golden_hours"])
        extra = ", ".join(f"{n} {SLOT_TXT.get(k, k)}" for k, n in cnt.items() if k != "posted")
        L.append(f"• {html.escape(a['name'])}: đăng {cnt.get('posted', 0)}/{plan} khung giờ" + (f" ({extra})" if extra else ""))
        ls = core.account_state(a["name"]).get("login")
        if ls == "expired":
            problems.append(f"{a['name']}: phiên đăng nhập TikTok đã hết hạn, cần đăng nhập lại")
        elif not core.is_logged_in(a):
            problems.append(f"{a['name']}: chưa đăng nhập TikTok")

    # Chi phí AI
    u, since = _ai_cost(state.get)
    L += ["", "💰 <b>Chi phí AI (Agent Claude)</b>"]
    if agent.enabled(cfg) or u["usd"] > 0:
        L.append(f"Từ báo cáo trước: {round(since * agent.USD_VND):,} đ ({since:.3f} USD)".replace(",", "."))
        L.append(f"Tháng {u['month'][5:]}: {u['vnd']:,} đ ({u['usd']} USD) · {u['scripts']} kịch bản · "
                 f"{u['trends']} lần tìm trend".replace(",", "."))
        budget = float(agent.settings(cfg).get("monthly_budget_usd") or 0)
        if budget > 0:
            L.append(f"Ngân sách tháng: {_bar(u['usd'] * 100 / budget)} {round(u['usd'] * 100 / budget)}% của {budget:g} USD")
    else:
        L.append("Không dùng (Agent Claude đang tắt).")

    # Lỗi
    n_err, last_err = _log_errors(core.ROOT, dk)
    problems += [f"Lấy số liệu kênh – {e}" for e in (refresh_errs or [])]
    L += ["", "⚠️ <b>Lỗi và việc cần xử lý</b>" if problems or n_err else "✅ <b>Không có lỗi</b>"]
    L += [f"• {html.escape(p)}" for p in problems[:15]]
    if len(problems) > 15:
        L.append(f"• … và {len(problems) - 15} việc khác")
    if n_err:
        L.append(f"• Nhật ký có {n_err} dòng lỗi. Gần nhất:")
        L += [f"   – {html.escape(e)}" for e in last_err]

    # Tăng trưởng kênh
    L += ["", "📈 <b>Tăng trưởng kênh TikTok</b>"]
    grow = []
    total_f = total_1d = 0
    for a in accs:
        g = growth(hist.get(a["name"], []), goal)
        if not g:
            L.append(f"• {html.escape(a['name'])}: chưa có số liệu (đăng nhập TikTok để phần mềm lấy)")
            continue
        grow.append(g)
        total_f += g["followers"] or 0
        total_1d += g["followers_1d"] or 0
        name = f"@{g['handle']}" if g.get("handle") else a["name"]
        L.append(f"<b>{html.escape(name)}</b> ({html.escape(a['name'])})")
        f1, f7 = _d(g["followers_1d"]), _d(g["followers_7d"])
        L.append(f"   👥 {_n(g['followers'])} follower" + (f" ({f1} hôm nay" + (f", {f7} 7 ngày" if f7 else "") + ")" if f1 else ""))
        L.append(f"   ❤️ {_k(g['likes'])} thích {_d(g['likes_1d'])} · 🎞 {_n(g['videos'])} video"
                 + (f" · 👁 {_k(g['views'])} lượt xem ({g['views_videos']} video mới nhất) {_d(g['views_1d'])}" if g.get("views") is not None else ""))
        if goal:
            line = f"   🎯 {_bar(g['goal_pct'])} {g['goal_pct']}% mục tiêu {_n(goal)}"
            if (g["followers"] or 0) >= goal:
                line += " – ĐÃ ĐẠT 🎉"
            elif g["eta_days"]:
                line += f" · còn khoảng {g['eta_days']} ngày (≈+{str(g['rate_per_day']).replace('.', ',').removesuffix(',0')}/ngày)"
            L.append(line)
        if g["day"] != dk:
            L.append(f"   (số liệu cũ, cập nhật ngày {dt.date.fromisoformat(g['day']).strftime('%d/%m')})")
    if len(grow) > 1:
        L.append(f"Tổng {len(grow)} kênh: {_n(total_f)} follower ({_d(total_1d) or '±0'} hôm nay)")
    data = {"day": dk, "made": made, "posted": posted, "ready": ready_n, "problems": problems,
            "log_errors": n_err, "ai": u, "ai_since_last": since, "channels": grow}
    return "\n".join(L), data


# ------------------------------------------------------------------ gửi
def send_report(cfg, st, refresh=None):
    from . import core
    s = settings(cfg)
    with SEND_LOCK:
        errs = refresh_all(cfg) if (s["refresh_stats"] if refresh is None else refresh) else []
        text, data = build(cfg, st, refresh_errs=errs)
        telegram.send(s["bot_token"], s["chat_id"], text)
        u = data["ai"]
        core.update_state(lambda x: x.update(report_ai={"month": u["month"], "usd": u["usd"]},
                                             report_last=dt.datetime.now().isoformat(timespec="seconds")))
        log.info("Đã gửi báo cáo hằng ngày qua Telegram.")
        return data


def maybe_send(cfg, st, now=None):
    """Gọi định kỳ (mỗi phút). Tới giờ thì gửi báo cáo, mỗi ngày một lần, lỗi thì thử lại sau 30 phút (tối đa 3 lần)."""
    from . import core
    if not ready(cfg):
        return False
    s = settings(cfg)
    now = now or dt.datetime.now()
    try:
        at = dt.time.fromisoformat(str(s["report_at"]))
    except ValueError:
        at = dt.time(22, 30)
    if now.time() < at:
        return False
    dk = now.date().isoformat()
    tr = core.load_state().get("report_try") or {}
    if tr.get("day") == dk and (tr.get("done") or tr.get("n", 0) >= 3):
        return False
    if tr.get("day") == dk and tr.get("at") and now - dt.datetime.fromisoformat(tr["at"]) < dt.timedelta(minutes=30):
        return False
    n = tr.get("n", 0) + 1 if tr.get("day") == dk else 1
    core.update_state(lambda x: x.update(report_try={"day": dk, "n": n, "at": now.isoformat(timespec="seconds")}))
    try:
        send_report(cfg, st)
        core.update_state(lambda x: x.update(report_try={"day": dk, "n": n, "done": True}))
        return True
    except Exception as e:
        log.warning("Chưa gửi được báo cáo Telegram (lần %d): %s", n, e)
        return False


def notify(cfg, text):
    """Báo ngay một việc quan trọng (đăng lỗi, hết phiên đăng nhập). Chạy nền, không làm chậm việc đăng."""
    s = settings(cfg)
    if not (ready(cfg) and s.get("notify_errors")):
        return

    def run():
        try:
            telegram.send(s["bot_token"], s["chat_id"], text)
        except Exception as e:
            log.warning("Không gửi được cảnh báo Telegram: %s", e)
    threading.Thread(target=run, daemon=True, name="telegram-notify").start()



def esc(x):
    return html.escape(str(x or ""))
