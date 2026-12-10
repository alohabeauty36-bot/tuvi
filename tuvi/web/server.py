"""Trang quản trị AppTuVi: http://127.0.0.1:8686 (chỉ truy cập được trên chính máy này)."""
import argparse
import collections
import datetime as dt
import json
import logging
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import uuid
import webbrowser
from pathlib import Path

from fastapi import Body, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import accounts as accounts_mod, agent, core, llm, phone, report, scriptgen, telegram, trends, updater
from ..knowledge import ANIMAL, CHI, EMOJI, HOURS, day_info, lunar_month_name
from ..scriptgen import lunar_day_word

ROOT = core.ROOT
STATIC = Path(__file__).resolve().parent / "static"
PORT = 8686
log = logging.getLogger("apptuvi.web")

app = FastAPI(title="AppTuVi", docs_url=None, redoc_url=None)


# ------------------------------------------------------------------ việc chạy nền
_local = threading.local()


class Job:
    def __init__(self, kind, title):
        self.id = uuid.uuid4().hex[:10]
        self.kind, self.title = kind, title
        self.status = "running"
        self.lines = collections.deque(maxlen=200)
        self.started = time.time()
        self.finished = None
        self.result = None
        self.error = None
        self.cancel = threading.Event()

    def to_dict(self, lines=8):
        return {"id": self.id, "kind": self.kind, "title": self.title, "status": self.status,
                "lines": list(self.lines)[-lines:], "started": self.started, "finished": self.finished,
                "result": self.result, "error": self.error}


JOBS = collections.OrderedDict()
_jobs_lock = threading.Lock()


class JobLogHandler(logging.Handler):
    def emit(self, record):
        job = getattr(_local, "job", None)
        if job is not None:
            try:
                job.lines.append(record.getMessage())
            except Exception:
                pass


def start_job(kind, title, fn, *args, **kw):
    job = Job(kind, title)
    with _jobs_lock:
        JOBS[job.id] = job
        while len(JOBS) > 40:
            JOBS.popitem(last=False)

    def run():
        _local.job = job
        try:
            job.result = fn(job, *args, **kw)
            job.status = "done"
        except Exception as e:
            job.status = "error"
            job.error = str(e) or e.__class__.__name__
            job.lines.append("Lỗi: " + job.error)
            log.error("Việc '%s' lỗi: %s\n%s", title, e, traceback.format_exc())
        finally:
            job.finished = time.time()
            _local.job = None

    threading.Thread(target=run, daemon=True, name=f"job-{job.id}").start()
    return job


# ------------------------------------------------------------------ chế độ tự động
class Scheduler:
    def __init__(self):
        self.thread = None
        self.stop_ev = threading.Event()
        self.started_at = None
        self.last_tick = None
        self.last_error = None

    @property
    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self):
        if self.running:
            return
        self.stop_ev.clear()
        self.started_at = time.time()
        self.thread = threading.Thread(target=self._loop, daemon=True, name="scheduler")
        self.thread.start()
        core.update_state(lambda s: s.update(autorun=True))
        log.info("Đã BẬT chế độ tự động.")

    def stop(self):
        self.stop_ev.set()
        core.update_state(lambda s: s.update(autorun=False))
        log.info("Đã TẮT chế độ tự động (việc đang làm dở sẽ chạy nốt).")

    def _loop(self):
        st = None
        while not self.stop_ev.is_set():
            try:
                cfg = core.load_cfg()
                st = st or core.get_store(cfg)
                core.tick(cfg, st)
                self.last_tick = time.time()
                self.last_error = None
            except Exception as e:
                self.last_error = str(e)
                log.exception("Lỗi ở chế độ tự động")
            self.stop_ev.wait(30)


SCHED = Scheduler()


def cleanup_loop():
    """Mỗi 15 phút xóa file video đã đăng quá hạn giữ (chạy cả khi đang tắt chế độ tự động)."""
    st = None
    while True:
        try:
            c = core.load_cfg()
            st = st or core.get_store(c)
            core.cleanup_posted(c, st)
        except Exception:
            log.exception("Lỗi khi dọn video đã đăng")
        time.sleep(15 * 60)


class ReportWatcher:
    """Mỗi phút xem đã tới giờ gửi báo cáo Telegram chưa (chạy cả khi chế độ tự động đang tắt)."""

    def __init__(self):
        self.last_error = None

    def loop(self):
        st = None
        while True:
            time.sleep(60)
            try:
                c = core.load_cfg()
                if report.ready(c):
                    st = st or core.get_store(c)
                    report.maybe_send(c, st)
                self.last_error = None
            except Exception as e:
                self.last_error = str(e)
                log.exception("Lỗi khi gửi báo cáo Telegram")


REPORTER = ReportWatcher()


# ------------------------------------------------------------------ tự cập nhật
class UpdateWatcher:
    """- Có ai git pull bằng tay -> tự khởi động lại để chạy code mới.
    - Bật tự cập nhật -> định kỳ kiểm tra GitHub, có bản mới thì tải về và khởi động lại.
    Chỉ làm khi phần mềm đang rảnh (không dựng video, không mở Chrome)."""

    def __init__(self):
        self.started_sha = updater.head_sha()
        self.started_fp = updater.code_fingerprint()
        self.started = time.time()
        self.pending = None  # "reload" | "update"
        self.busy = False

    def _idle_locks(self):
        locks = [core.RENDER_LOCK, core.BROWSER_LOCK, core.PRODUCE_LOCK]
        got = []
        for lk in locks:
            if lk.acquire(blocking=False):
                got.append(lk)
            else:
                for g in got:
                    g.release()
                return None
        if any(j.status == "running" and j.kind != "update" for j in list(JOBS.values())):
            for g in got:
                g.release()
            return None
        return got

    def run_now(self, kind, job=None):
        """Cập nhật/khởi động lại ngay khi rảnh. Giữ khóa để không việc mới nào bắt đầu."""
        self.busy = True
        try:
            while True:
                got = self._idle_locks()
                if got:
                    break
                if job is not None:
                    job.lines.append("Đang chờ việc đang làm xong...")
                time.sleep(10)
            if kind == "update":
                res = updater.apply()
                if job is not None:
                    job.lines.append(f"Đã tải bản {res['version'].get('short')}. Đang khởi động lại...")
                    job.result = res
                    job.status = "done"
                    job.finished = time.time()
                time.sleep(1.5)
            updater.restart()
        finally:
            self.busy = False

    def loop(self):
        last_check = time.time() - updater.settings()["check_hours"] * 3600 + 180  # kiểm tra lần đầu sau 3 phút
        while True:
            time.sleep(30)
            try:
                if self.busy:
                    continue
                if updater.code_fingerprint() != self.started_fp:
                    time.sleep(5)  # chờ chép/pull xong hết các file
                    log.info("Code trong thư mục đã thay đổi. Sẽ khởi động lại khi rảnh để chạy code mới.")
                    self.pending = "reload"
                    self.run_now("reload")
                    continue
                us = updater.settings()
                if us["auto"] and time.time() - last_check >= us["check_hours"] * 3600:
                    last_check = time.time()
                    res = updater.check()
                    if res.get("behind"):
                        log.info("Có %d bản cập nhật mới, sẽ tự cập nhật khi rảnh.", res["behind"])
                        self.pending = "update"
                        self.run_now("update")
            except Exception:
                log.exception("Lỗi khi tự cập nhật")


UPD = UpdateWatcher()


# ------------------------------------------------------------------ tiện ích
def cfg():
    return core.load_cfg()


_tl = threading.local()


def store():
    """Mỗi luồng giữ 1 kết nối SQLite riêng."""
    if getattr(_tl, "store", None) is None:
        _tl.store = core.get_store(cfg())
    return _tl.store


def row_dict(r):
    d = dict(r)
    try:
        d["hashtags"] = json.loads(d.get("hashtags") or "[]")
    except Exception:
        d["hashtags"] = []
    d["exists"] = bool(d.get("path")) and Path(d["path"]).exists()
    return d


def account_public(a, c=None):
    s = core.account_state(a["name"])
    return {
        "name": a["name"], "enabled": a["enabled"], "channel_name": a.get("channel_name", ""),
        "proxy": a.get("proxy", ""), "has_proxy": bool(a["proxy_cfg"]),
        "proxy_server": a["proxy_cfg"]["server"] if a["proxy_cfg"] else "",
        "golden_hours": a["golden_hours"], "content": a["content"], "tuoi_count": a.get("tuoi_count", 0),
        "voice": a.get("voice", ""), "style": a.get("style", "thay"), "mode": a.get("mode", "post"),
        "cta": a.get("cta") or [], "device": a.get("device") or "pc",
        "logged_in": a.get("device") == "phone" or core.is_logged_in(a), "login_state": s.get("login"), "last_post": s.get("last_post"),
        "chrome_open": a["name"] in OPEN_PROFILES and OPEN_PROFILES[a["name"]].status == "running",
        "busy": core.account_busy(a["name"]),
        "proxy_check": s.get("proxy_check"),
        "tiktok": s.get("tiktok") or None,
        "avatar_url": (f"/api/accounts/{a['name']}/avatar?v={(s.get('tiktok') or {}).get('updated_at', '')}"
                       if core.avatar_path(a["name"]).exists() else None),
    }


# ------------------------------------------------------------------ API: tổng quan
@app.get("/api/status")
def api_status():
    c = cfg()
    st = store()
    today = dt.date.today().isoformat()
    q = lambda sql, *a: st.db.execute(sql, a).fetchone()[0]  # noqa: E731
    try:
        accs = core.get_accounts(c)
        acc_err = None
    except Exception as e:
        accs, acc_err = [], str(e)
    sch = c.get("schedule", {})
    produce_at = sch.get("produce_at", "04:30")
    now = dt.datetime.now()
    nxt = dt.datetime.combine(now.date(), dt.time.fromisoformat(produce_at))
    if now >= nxt:
        done = all(st.produced(f"{today}|{a['name']}") for a in accs if a["enabled"])
        nxt = nxt + dt.timedelta(days=1) if done else now.replace(second=0, microsecond=0)
    return {
        "scheduler": {"running": SCHED.running, "started_at": SCHED.started_at, "last_tick": SCHED.last_tick,
                      "error": SCHED.last_error, "next_produce": nxt.isoformat(timespec="minutes")},
        "counts": {
            "made_today": q("SELECT COUNT(*) FROM videos WHERE substr(created_at,1,10)=?", today),
            "posted_today": q("SELECT COUNT(*) FROM videos WHERE status='posted' AND substr(posted_at,1,10)=?", today),
            "ready": q("SELECT COUNT(*) FROM videos WHERE status='ready'"),
            "failed": q("SELECT COUNT(*) FROM videos WHERE status='failed'"),
        },
        "accounts": [account_public(a) for a in accs],
        "accounts_error": acc_err,
        "tiktok_enabled": c.get("tiktok", {}).get("enabled", True),
        "time": now.isoformat(timespec="seconds"),
        "first_run": not (ROOT / "accounts.yaml").exists(),
        "version": UPD.started_sha,
        "build": UPD.started_fp,
        "update": {"behind": updater.load_state().get("behind", 0), "pending": UPD.pending},
    }


@app.post("/api/scheduler/{action}")
def api_scheduler(action: str):
    if action == "start":
        SCHED.start()
    elif action == "stop":
        SCHED.stop()
    else:
        raise HTTPException(404)
    return {"running": SCHED.running if action == "start" else False}


@app.get("/api/schedule/today")
def api_schedule_today():
    c = cfg()
    st = store()
    now = dt.datetime.now()
    today = now.date()
    info = day_info(today)
    window = int(c.get("schedule", {}).get("window_minutes", 45))
    lanes = []
    try:
        accs = core.get_accounts(c)
    except Exception:
        accs = []
    for a in accs:
        slots = []
        for h in a["golden_hours"]:
            r = st.db.execute("SELECT s.status, s.video_id, s.note, v.title FROM slots s LEFT JOIN videos v "
                              "ON v.id = s.video_id WHERE s.day=? AND s.time=? AND s.account=?",
                              (today.isoformat(), h, a["name"])).fetchone()
            if r:
                slots.append({"time": h, "status": r["status"], "video_id": r["video_id"], "title": r["title"],
                              "note": r["note"]})
            else:
                t = dt.datetime.combine(today, dt.time.fromisoformat(h))
                up = st.next_ready(max(now, t), a["name"]) if a["enabled"] else None
                status = "planned" if t > now else ("due" if now <= t + dt.timedelta(minutes=window) else "missed")
                slots.append({"time": h, "status": status if a["enabled"] else "off",
                              "video_id": up["id"] if up else None, "title": up["title"] if up else None})
        lanes.append({"account": a["name"], "enabled": a["enabled"], "slots": slots})
    return {
        "date": today.isoformat(), "weekday": info["weekday"], "lunar": info["lunar_str"],
        "lunar_text": f"{lunar_day_word(info['lunar'][0])} {lunar_month_name(info['lunar'][1])}"
                      + (" nhuận" if info["lunar"][3] else "") + f" ({info['month_canchi']})",
        "day_canchi": info["day_canchi"], "month_canchi": info["month_canchi"], "year_canchi": info["year_canchi"],
        "hoang_dao": info["hoang_dao"], "chi": CHI, "hours": HOURS,
        "produce_at": c.get("schedule", {}).get("produce_at", "04:30"), "lanes": lanes,
        "now": now.isoformat(timespec="seconds"),
    }


# ------------------------------------------------------------------ API: tài khoản
@app.get("/api/accounts")
def api_accounts():
    c = cfg()
    return {"accounts": [account_public(a) for a in core.get_accounts(c)],
            "voices": core.voice_presets((c.get("tts", {}) or {}).get("mode", "v3turbo")),
            "defaults": {"golden_hours": c.get("schedule", {}).get("golden_hours", [])}}


def _validate_account(a):
    import re
    name = str(a.get("name", "")).strip()
    if not re.match(r"^[A-Za-z0-9_\-]{2,24}$", name):
        raise HTTPException(400, "Tên tài khoản chỉ gồm chữ không dấu, số, _ hoặc - (2–24 ký tự).")
    try:
        accounts_mod.parse_proxy(a.get("proxy"))
    except ValueError as e:
        raise HTTPException(400, str(e))
    hours = []
    for h in a.get("golden_hours") or []:
        try:
            hours.append(dt.time.fromisoformat(str(h).strip()).strftime("%H:%M"))
        except ValueError:
            raise HTTPException(400, f"Giờ đăng không hợp lệ: {h} (đúng dạng 19:30)")
    content = [x for x in a.get("content") or [] if x in accounts_mod.CONTENT_TYPES]
    if not content:
        raise HTTPException(400, "Chọn ít nhất 1 loại nội dung.")
    return {"name": name, "enabled": bool(a.get("enabled", True)), "channel_name": str(a.get("channel_name", "")),
            "proxy": str(a.get("proxy") or "").strip(), "golden_hours": sorted(set(hours)), "content": content,
            "tuoi_count": max(0, min(6, int(a.get("tuoi_count") or 0))), "voice": str(a.get("voice") or ""),
            "style": a.get("style") if a.get("style") in ("thay", "cosmic") else "thay",
            "mode": a.get("mode") if a.get("mode") in ("post", "draft") else "draft",
            "cta": _cta_lines(a.get("cta")),
            "device": "phone" if a.get("device") == "phone" else "pc"}


def _cta_lines(v):
    if isinstance(v, str):
        v = v.splitlines()
    out = [str(x).strip() for x in (v or []) if str(x).strip()]
    if any(len(x) > 220 for x in out):
        raise HTTPException(400, "Mỗi câu kêu gọi nên ngắn, tối đa 220 ký tự.")
    return out[:12]


@app.post("/api/accounts")
def api_account_create(a: dict = Body(...)):
    new = _validate_account(a)
    items = core.load_accounts_raw()
    if any(x.get("name") == new["name"] for x in items):
        raise HTTPException(400, f"Đã có tài khoản tên {new['name']}.")
    items.append(new)
    core.save_accounts_raw(items)
    return {"ok": True}


@app.put("/api/accounts/{name}")
def api_account_update(name: str, a: dict = Body(...)):
    a["name"] = name
    new = _validate_account(a)
    items = core.load_accounts_raw()
    for i, x in enumerate(items):
        if x.get("name") == name:
            items[i] = new
            break
    else:
        raise HTTPException(404, "Không thấy tài khoản")
    core.save_accounts_raw(items)
    return {"ok": True}


@app.delete("/api/accounts/{name}")
def api_account_delete(name: str, remove_profile: bool = False):
    items = [x for x in core.load_accounts_raw() if x.get("name") != name]
    core.save_accounts_raw(items)
    if remove_profile:
        shutil.rmtree(ROOT / "chrome_profiles" / name, ignore_errors=True)
        core.update_state(lambda s: s.get("accounts", {}).pop(name, None))
    return {"ok": True}


@app.post("/api/accounts/{name}/login")
def api_account_login(name: str):
    acc = accounts_mod.find(core.get_accounts(cfg()), name)
    if core.account_busy(name):
        raise HTTPException(400, f"Chrome của {name} đang mở. Hãy đóng cửa sổ đó trước.")
    job = start_job("login", f"Đăng nhập {name}", lambda job: core.login_account(acc, job.cancel))
    return job.to_dict()


OPEN_PROFILES = {}


@app.post("/api/accounts/{name}/open")
def api_account_open(name: str, p: dict = Body(default={})):
    acc = accounts_mod.find(core.get_accounts(cfg()), name)
    j = OPEN_PROFILES.get(name)
    if j and j.status == "running":
        raise HTTPException(400, f"Chrome của {name} đang mở rồi.")
    if core.account_busy(name):
        raise HTTPException(400, f"Chrome của {name} đang được dùng để đăng video. Thử lại sau ít phút.")
    url = {"studio": None, "home": "https://www.tiktok.com/", "upload": "https://www.tiktok.com/tiktokstudio/upload"}.get(
        p.get("page") or "studio")
    job = start_job("open", f"Chrome của {name}", lambda job: core.open_account(acc, job.cancel, url))
    OPEN_PROFILES[name] = job
    return job.to_dict()


@app.get("/api/accounts/{name}/avatar")
def api_account_avatar(name: str):
    p = core.avatar_path(name)
    if not re.match(r"^[A-Za-z0-9_\-]+$", name) or not p.exists():
        raise HTTPException(404, "Chưa có ảnh đại diện")
    return FileResponse(p, media_type="image/jpeg")


@app.post("/api/accounts/{name}/profile")
def api_account_profile(name: str):
    acc = accounts_mod.find(core.get_accounts(cfg()), name)
    if core.account_busy(name):
        raise HTTPException(400, f"Chrome của {name} đang mở hoặc đang đăng video. Thử lại sau.")
    return start_job("profile", f"Lấy thông tin TikTok của {name}", lambda job: core.refresh_profile(acc)).to_dict()


@app.post("/api/accounts-profile")
def api_accounts_profile_all():
    """Cập nhật thông tin kênh cho mọi tài khoản đã đăng nhập (lần lượt từng tài khoản)."""
    accs = [a for a in core.get_accounts(cfg()) if a.get("device") != "phone" and core.is_logged_in(a)]
    if not accs:
        raise HTTPException(400, "Chưa có tài khoản nào đăng nhập TikTok.")

    def run(job):
        done = []
        for a in accs:
            if job.cancel.is_set():
                break
            try:
                core.refresh_profile(a)
                done.append(a["name"])
            except Exception as e:
                log.warning("%s", e)
        return {"done": done}
    return start_job("profile", "Lấy thông tin TikTok các tài khoản", run).to_dict()


@app.post("/api/accounts/{name}/close")
def api_account_close(name: str):
    j = OPEN_PROFILES.get(name)
    if j and j.status == "running":
        j.cancel.set()
    return {"ok": True}


@app.post("/api/accounts/{name}/logout")
def api_account_logout(name: str):
    shutil.rmtree(ROOT / "chrome_profiles" / name, ignore_errors=True)
    core.set_account_state(name, login="expired")
    return {"ok": True}


@app.post("/api/accounts/{name}/proxy-test")
def api_account_proxy(name: str):
    acc = accounts_mod.find(core.get_accounts(cfg()), name)
    return core.check_proxy(acc)


@app.post("/api/proxy-test")
def api_proxy_test(p: dict = Body(...)):
    """Kiểm tra một proxy vừa nhập (chưa cần lưu tài khoản)."""
    try:
        pc = accounts_mod.parse_proxy(p.get("proxy"))
    except ValueError as e:
        raise HTTPException(400, str(e))
    return core.check_proxy({"name": "_thu_", "proxy_cfg": pc}, save=False)


# ------------------------------------------------------------------ API: video
@app.get("/api/videos")
def api_videos(status: str = "", account: str = "", limit: int = 200):
    st = store()
    sql, args = "SELECT * FROM videos WHERE 1=1", []
    if status:
        sql += " AND status=?"
        args.append(status)
    if account:
        sql += " AND account=?"
        args.append(account)
    sql += " ORDER BY id DESC LIMIT ?"
    args.append(limit)
    st.next_ready()  # cập nhật video hết hạn
    rows = [row_dict(r) for r in st.db.execute(sql, args).fetchall()]
    counts = dict(st.db.execute("SELECT status, COUNT(*) FROM videos GROUP BY status").fetchall())
    return {"videos": rows, "counts": counts}


def _video(vid):
    r = store().get(vid)
    if not r:
        raise HTTPException(404, "Không thấy video")
    return r


@app.get("/api/videos/{vid}/file")
def api_video_file(vid: int):
    r = _video(vid)
    if not Path(r["path"]).exists():
        raise HTTPException(404, "File video đã bị xóa")
    return FileResponse(r["path"], media_type="video/mp4")


@app.get("/api/videos/{vid}/thumb")
def api_video_thumb(vid: int):
    r = _video(vid)
    thumb = ROOT / "data" / "thumbs" / f"{vid}.jpg"
    if not thumb.exists():
        if not Path(r["path"]).exists():
            raise HTTPException(404)
        thumb.parent.mkdir(parents=True, exist_ok=True)
        from ..render import ffmpeg_exe
        subprocess.run([ffmpeg_exe(), "-y", "-loglevel", "error", "-ss", "6", "-i", r["path"], "-frames:v", "1",
                        "-vf", "scale=360:-1", "-q:v", "4", str(thumb)], check=False)
        if not thumb.exists():
            raise HTTPException(404)
    return FileResponse(thumb, media_type="image/jpeg", headers={"Cache-Control": "max-age=86400"})


@app.patch("/api/videos/{vid}")
def api_video_patch(vid: int, p: dict = Body(...)):
    r = _video(vid)
    st = store()
    fields = {}
    if "caption" in p:
        fields["caption"] = str(p["caption"])[:2000]
    if "hashtags" in p:
        tags = [t if t.startswith("#") else "#" + t for t in (str(x).strip() for x in p["hashtags"]) if t]
        fields["hashtags"] = json.dumps(tags, ensure_ascii=False)
    if "account" in p:
        accounts_mod.find(core.get_accounts(cfg()), p["account"])
        fields["account"] = p["account"]
    if p.get("status") == "ready":
        now = dt.datetime.now()
        fields.update(status="ready", error=None, attempts=0)
        if r["expires_at"] < now.isoformat():
            fields["expires_at"] = (now + dt.timedelta(days=2)).isoformat(timespec="seconds")
    if fields:
        st.db.execute(f"UPDATE videos SET {', '.join(k + '=?' for k in fields)} WHERE id=?", (*fields.values(), vid))
        st.db.commit()
    return row_dict(st.get(vid))


@app.delete("/api/videos/{vid}")
def api_video_delete(vid: int, remove_file: bool = True):
    r = _video(vid)
    st = store()
    if remove_file and r["path"]:
        Path(r["path"]).unlink(missing_ok=True)
    (ROOT / "data" / "thumbs" / f"{vid}.jpg").unlink(missing_ok=True)
    st.db.execute("DELETE FROM videos WHERE id=?", (vid,))
    st.db.commit()
    return {"ok": True}


@app.post("/api/videos/{vid}/post")
def api_video_post(vid: int):
    r = _video(vid)

    def work(job):
        c = cfg()
        st = core.get_store(c)
        acc = accounts_mod.find(core.get_accounts(c), r["account"])
        if not core.post_row(c, st, st.get(vid), acc):
            raise RuntimeError(st.get(vid)["error"] or "Đăng không thành công")
        return {"video_id": vid}

    return start_job("post", f"Đăng “{r['title']}” lên {r['account']}", work).to_dict()


# ------------------------------------------------------------------ API: tạo video
@app.post("/api/make")
def api_make(p: dict = Body(...)):
    c = cfg()
    accs = core.get_accounts(c)
    if not accs:
        raise HTTPException(400, "Hãy thêm tài khoản trước.")
    acc = accounts_mod.find(accs, p.get("account") or accs[0]["name"])
    kind = p.get("kind", "ngay")
    if kind == "ngay":
        d = dt.date.fromisoformat(p.get("date") or dt.date.today().isoformat())
        label = "NGÀY MAI" if p.get("label") == "NGÀY MAI" else "HÔM NAY"
        script = scriptgen.build_day_script(d, label, salt=acc["name"])
    else:
        chi = int(p.get("chi", 0))
        y, m = map(int, (p.get("month") or dt.date.today().strftime("%Y-%m")).split("-"))
        script = scriptgen.build_month_script(chi, y, m, salt=acc["name"])
    script["key"] = f"{acc['name']}-{script['key']}-{int(time.time())}"
    queue = bool(p.get("queue", True))

    def work(job):
        job.lines.append("Đang chờ tới lượt dựng video...")
        sc, path, dur = core.build_and_render(c, script, ROOT / c.get("output_dir", "output") / "thu_cong",
                                              acc=acc)
        st = core.get_store(c)
        n = dt.datetime.now()
        st.add_video(sc, path, dur, n, n + dt.timedelta(days=3), 4, account=acc["name"])
        vid = st.db.execute("SELECT id FROM videos WHERE key=?", (sc["key"],)).fetchone()[0]
        if not queue:  # chỉ lưu để xem, không tự đăng
            st.db.execute("UPDATE videos SET status='saved' WHERE id=?", (vid,))
            st.db.commit()
        return {"video_id": vid, "path": str(path), "duration": dur}

    return start_job("make", script["title"] + f" ({acc['name']})", work).to_dict()


@app.post("/api/produce")
def api_produce(p: dict = Body(default={})):
    def work(job):
        c = cfg()
        core.produce(c, core.get_store(c), force=bool(p.get("force")), only=p.get("account") or None)
        return {}
    return start_job("produce", "Làm video cả ngày cho các tài khoản", work).to_dict()


# ------------------------------------------------------------------ API: xu hướng
_trend_cache = {}


@app.get("/api/trends")
def api_trends():
    return {**(_trend_cache or {"empty": True}), "ai": agent.cached_brief(cfg(), max_age_hours=72),
            "agent_enabled": agent.enabled(cfg()), "has_key": bool(agent.api_key(cfg()))}


@app.post("/api/trends/ai")
def api_trends_ai():
    """Agent Claude tìm trend trên web (luôn tìm mới, bỏ qua kết quả đã lưu)."""
    c = cfg()
    if not agent.api_key(c):
        raise HTTPException(400, "Chưa có API key Claude. Vào Cài đặt > AI, chọn Anthropic Claude và dán API key.")

    def work(job):
        job.lines.append("Claude đang đọc tin tức và tìm trên web...")
        return agent.find_trends(c, force=True)
    return start_job("trends_ai", "Claude tìm trend tử vi hôm nay", work).to_dict()


@app.get("/api/agent/usage")
def api_agent_usage():
    return agent.usage_summary()


@app.post("/api/agent/test")
def api_agent_test():
    return agent.test(cfg())


@app.post("/api/trends/scan")
def api_trends_scan():
    def work(job):
        r = trends.gather(cfg().get("trends", {}).get("queries", ["tử vi"]))
        res = {"chi_rank": [{"chi": CHI[c], "animal": ANIMAL[c], "emoji": EMOJI[c], "count": n} for c, n in r["chi_rank"]],
               "suggestions": r["suggestions"][:24], "titles": r["titles"][:40], "trends": r["trends"],
               "hints": r["hints"], "scanned_at": dt.datetime.now().isoformat(timespec="minutes")}
        _trend_cache.clear()
        _trend_cache.update(res)
        return res
    return start_job("trends", "Quét chủ đề tử vi đang hot", work).to_dict()


# ------------------------------------------------------------------ API: cài đặt
@app.get("/api/settings")
def api_settings():
    c = cfg()
    key = (c.get("llm", {}) or {}).get("api_key", "")
    c.setdefault("llm", {})["api_key"] = ("•" * 8 + key[-4:]) if key else ""
    tg = report.settings(c)
    tok = str(tg.get("bot_token") or "")
    c["telegram"] = {**tg, "bot_token": ("•" * 8 + tok[-4:]) if tok else ""}
    c["phone"] = phone.settings(c)
    return {"settings": c, "report_last": core.load_state().get("report_last"), "phone_state": core.load_state().get("phone") or {}, "voices": core.voice_presets((c.get("tts", {}) or {}).get("mode", "v3turbo")),
            "llm_models": llm.CLAUDE_MODELS, "agent": agent.settings(c), "agent_usage": agent.usage_summary(),
            "agent_script_models": agent.SCRIPT_MODELS, "agent_trend_models": agent.TREND_MODELS}


@app.post("/api/llm/test")
def api_llm_test(p: dict = Body(...)):
    """Thử kết nối AI với cài đặt đang nhập trên màn hình (chưa cần lưu)."""
    saved = cfg().get("llm", {}) or {}
    c = {**saved, "provider": p.get("provider") or saved.get("provider"), "model": p.get("model", saved.get("model"))}
    k = str(p.get("api_key") or "")
    c["api_key"] = saved.get("api_key", "") if (not k or k.startswith("•")) else k
    if c["provider"] in (None, "", "none"):
        return {"ok": False, "error": "Chưa chọn nhà cung cấp AI."}
    return llm.test(c)


@app.put("/api/settings")
def api_settings_save(new: dict = Body(...)):
    c = cfg()
    for sec in ("video", "tts", "llm", "trends", "schedule", "tiktok", "cta", "agent", "storage", "telegram", "phone"):
        if isinstance(new.get(sec), dict):
            c.setdefault(sec, {}).update(new[sec])
    if isinstance(new.get("cta"), dict):
        c["cta"]["lines"] = _cta_lines(new["cta"].get("lines"))
        c["cta"]["button"] = str(c["cta"].get("button") or "").strip()[:16]
    if isinstance(new.get("storage"), dict):
        sg = c["storage"]
        sg["delete_posted"] = bool(sg.get("delete_posted", True))
        try:
            sg["delete_after_hours"] = max(0, min(720, float(sg.get("delete_after_hours", 24))))
        except (TypeError, ValueError):
            raise HTTPException(400, "Số giờ giữ video đã đăng không hợp lệ.")
    if isinstance(new.get("agent"), dict):
        ag = c["agent"]
        ids = [m["id"] for m in agent.SCRIPT_MODELS]
        if ag.get("script_model") not in ids:
            ag["script_model"] = agent.DEFAULTS["script_model"]
        if ag.get("trend_model") not in [m["id"] for m in agent.TREND_MODELS]:
            ag["trend_model"] = agent.DEFAULTS["trend_model"]
        try:
            ag["max_searches"] = max(0, min(10, int(ag.get("max_searches", 3))))
            ag["trend_cache_hours"] = max(1, min(72, float(ag.get("trend_cache_hours", 12))))
            ag["monthly_budget_usd"] = max(0.0, float(ag.get("monthly_budget_usd", 5)))
        except (TypeError, ValueError):
            raise HTTPException(400, "Số trong mục Agent AI không hợp lệ.")
        ag["enabled"] = bool(ag.get("enabled"))
        ag["web_search"] = bool(ag.get("web_search", True))
    if isinstance(new.get("telegram"), dict):
        tg = c["telegram"]
        tok = str(tg.get("bot_token") or "").strip()
        tg["bot_token"] = _saved_tg_token() if tok.startswith("•") else tok
        tg["chat_id"] = str(tg.get("chat_id") or "").strip()
        try:
            dt.time.fromisoformat(str(tg.get("report_at") or "22:30"))
            tg["follower_goal"] = max(0, int(tg.get("follower_goal") or 0))
        except (TypeError, ValueError):
            raise HTTPException(400, "Giờ gửi báo cáo hoặc mục tiêu follower không hợp lệ (giờ đúng dạng 22:30).")
        for k in ("enabled", "refresh_stats", "notify_errors"):
            tg[k] = bool(tg.get(k))
        if tg["enabled"] and not (tg["bot_token"] and tg["chat_id"]):
            raise HTTPException(400, "Muốn bật báo cáo Telegram, hãy dán mã bot và chat ID trước.")
    if isinstance(new.get("phone"), dict):
        ph = c["phone"]
        ph["enabled"] = bool(ph.get("enabled"))
        ph["bot_username"] = str(ph.get("bot_username") or "").strip().lstrip("@")
        if ph["enabled"] and not ph["bot_username"]:
            raise HTTPException(400, "Muốn đăng bằng điện thoại, hãy nhập tên bot của điện thoại.")
        if ph["enabled"] and not report.settings(c).get("bot_token"):
            raise HTTPException(400, "Đăng bằng điện thoại cần mã bot Telegram của máy tính (mục Báo cáo Telegram).")
    if "channel_name" in new:
        c["channel_name"] = str(new["channel_name"])
    k = (new.get("llm") or {}).get("api_key")
    if k is not None and str(k).startswith("•"):
        c["llm"]["api_key"] = (core.load_cfg().get("llm", {}) or {}).get("api_key", "")
    try:
        dt.time.fromisoformat(c["schedule"]["produce_at"])
    except Exception:
        raise HTTPException(400, "Giờ làm video không hợp lệ (đúng dạng 04:30).")
    core.save_cfg(c)
    return {"ok": True}


def _saved_tg_token():
    return str(report.settings(core.load_cfg()).get("bot_token") or "")


def _tg_token(p):
    k = str((p or {}).get("bot_token") or "").strip()
    return _saved_tg_token() if (not k or k.startswith("•")) else k


# ------------------------------------------------------------------ API: báo cáo Telegram, tăng trưởng kênh
@app.post("/api/telegram/find-chat")
def api_tg_find_chat(p: dict = Body(default={})):
    """Tìm chat ID từ các tin người dùng vừa nhắn cho bot."""
    try:
        tok = _tg_token(p)
        return {"ok": True, "bot": telegram.bot_name(tok), "chats": telegram.find_chats(tok)}
    except telegram.TelegramError as e:
        return {"ok": False, "error": str(e)}


@app.post("/api/telegram/test")
def api_tg_test(p: dict = Body(default={})):
    """Gửi thử một tin với mã bot và chat ID đang nhập (chưa cần lưu)."""
    chat = str(p.get("chat_id") or report.settings(cfg()).get("chat_id") or "").strip()
    try:
        tok = _tg_token(p)
        telegram.send(tok, chat, "✅ <b>AppTuVi</b> đã kết nối được với Telegram. Báo cáo công việc sẽ gửi về đây mỗi ngày.")
        return {"ok": True, "bot": telegram.bot_name(tok)}
    except telegram.TelegramError as e:
        return {"ok": False, "error": str(e)}


@app.post("/api/phone/ping")
def api_phone_ping():
    """Gửi thử sang điện thoại: danh sách tài khoản đăng bằng điện thoại + lời hỏi thăm."""
    c = cfg()
    if not phone.ready(c):
        return {"ok": False, "error": "Hãy bật “Đăng bằng điện thoại”, nhập tên bot điện thoại và mã bot máy tính, rồi Lưu cài đặt."}
    try:
        accs = phone.ping(c)
        return {"ok": True, "accounts": accs, "pc_bot": telegram.bot_name(phone.token(c)),
                "phone": core.load_state().get("phone") or {}}
    except telegram.TelegramError as e:
        msg = str(e)
        if "bot" in msg.lower() and ("can't" in msg.lower() or "forbidden" in msg.lower() or "not found" in msg.lower()):
            msg += " Kiểm tra tên bot điện thoại và bật Bot-to-Bot Communication cho cả 2 bot trong @BotFather."
        return {"ok": False, "error": msg}


@app.post("/api/phone/stats")
def api_phone_stats():
    c = cfg()
    if not phone.ready(c):
        return {"ok": False, "error": "Chưa cài đăng bằng điện thoại."}
    try:
        phone.request_stats(c)
        return {"ok": True}
    except telegram.TelegramError as e:
        return {"ok": False, "error": str(e)}


@app.get("/api/phone/status")
def api_phone_status():
    c = cfg()
    return {"ready": phone.ready(c), "state": core.load_state().get("phone") or {},
            "waiting": len(core.load_state().get("phone_sent") or {}), "watcher_error": phone.WATCHER.last_error}


@app.post("/api/telegram/report")
def api_tg_report(p: dict = Body(default={})):
    """Gửi báo cáo ngay (dùng cài đặt đã lưu)."""
    c = cfg()
    s = report.settings(c)
    if not (s["bot_token"] and s["chat_id"]):
        raise HTTPException(400, "Chưa cài bot Telegram. Dán mã bot và chat ID rồi bấm Lưu cài đặt trước.")

    def work(job):
        refresh = bool(p.get("refresh", s["refresh_stats"]))
        if refresh:
            job.lines.append("Đang lấy số liệu mới của từng kênh TikTok...")
        d = report.send_report(c, core.get_store(c), refresh=refresh)
        return {"channels": len(d["channels"]), "problems": len(d["problems"])}
    return start_job("report", "Gửi báo cáo qua Telegram", work).to_dict()


@app.get("/api/report/preview")
def api_report_preview():
    """Xem trước nội dung báo cáo (không gửi, không mở Chrome)."""
    c = cfg()
    text, _ = report.build(c, core.get_store(c))
    return {"text": text}


@app.get("/api/channels/growth")
def api_channels_growth(days: int = 30):
    c = cfg()
    goal = int(report.settings(c).get("follower_goal") or 0)
    hist = report.history(c, days=max(2, min(180, days)))
    out = []
    for a in core.get_accounts(c):
        g = report.growth(hist.get(a["name"], []), goal)
        out.append({"account": a["name"], "enabled": a["enabled"], **(g or {"series": []})})
    return {"goal": goal, "channels": out}


@app.post("/api/upload-voice")
async def api_upload_voice(file: UploadFile = File(...)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in (".wav", ".mp3", ".flac", ".m4a"):
        raise HTTPException(400, "Chỉ nhận file .wav, .mp3, .flac, .m4a")
    d = ROOT / "data" / "voices"
    d.mkdir(parents=True, exist_ok=True)
    name = "".join(ch for ch in Path(file.filename).stem if ch.isalnum() or ch in "-_")[:40] or "giong"
    out = d / f"{name}_{int(time.time())}{ext}"
    out.write_bytes(await file.read())
    return {"path": str(out)}


# ------------------------------------------------------------------ API: việc nền, nhật ký
@app.get("/api/jobs")
def api_jobs():
    with _jobs_lock:
        jobs = [j.to_dict() for j in reversed(JOBS.values())]
    return {"jobs": jobs[:15]}


@app.post("/api/jobs/{jid}/cancel")
def api_job_cancel(jid: str):
    j = JOBS.get(jid)
    if not j:
        raise HTTPException(404)
    j.cancel.set()
    return {"ok": True}


@app.get("/api/logs")
def api_logs(lines: int = 400, level: str = ""):
    p = ROOT / "logs" / "apptuvi.log"
    if not p.exists():
        return {"lines": []}
    with open(p, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - 400_000))
        data = f.read().decode("utf-8", "ignore").splitlines()[-lines * 3:]
    out = []
    for line in data:
        parts = line.split(" ", 3)
        if len(parts) == 4 and parts[2] in ("INFO", "WARNING", "ERROR"):
            out.append({"time": parts[0] + " " + parts[1], "level": parts[2], "msg": parts[3]})
        elif out:
            out[-1]["msg"] += "\n" + line
    if level:
        out = [x for x in out if x["level"] == level]
    return {"lines": out[-lines:]}


# ------------------------------------------------------------------ API: cập nhật
@app.get("/api/update")
def api_update():
    return {"version": updater.current_version(), "state": updater.load_state(), "settings": updater.settings(),
            "pending": UPD.pending}


@app.post("/api/update/check")
def api_update_check():
    return updater.check()


@app.post("/api/update/apply")
def api_update_apply():
    if UPD.busy:
        raise HTTPException(400, "Đang cập nhật rồi.")
    UPD.pending = "update"
    return start_job("update", "Cập nhật phần mềm", lambda job: UPD.run_now("update", job)).to_dict()


@app.put("/api/update/settings")
def api_update_settings(p: dict = Body(...)):
    c = core.load_cfg()
    c.setdefault("update", {})["auto"] = bool(p.get("auto", True))
    core.save_cfg(c)
    return updater.settings()


# ------------------------------------------------------------------ API: hệ thống
def _startup_lnk():
    import os
    return Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup" / "AppTuVi.lnk"


@app.get("/api/system")
def api_system():
    win = sys.platform.startswith("win")
    return {"windows": win, "autostart": win and _startup_lnk().exists(), "root": str(ROOT)}


@app.post("/api/system/autostart")
def api_autostart(p: dict = Body(...)):
    if not sys.platform.startswith("win"):
        raise HTTPException(400, "Chỉ dùng được trên Windows.")
    lnk = _startup_lnk()
    if p.get("enabled"):
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:LNK); $s.TargetPath=$env:BAT; "
              "$s.Arguments='auto'; $s.WorkingDirectory=$env:DIR; $s.WindowStyle=7; $s.Save()")
        import os
        env = {**os.environ, "LNK": str(lnk), "BAT": str(ROOT / "AppTuVi.bat"), "DIR": str(ROOT)}
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], env=env, check=False,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    else:
        lnk.unlink(missing_ok=True)
    return {"autostart": lnk.exists()}


@app.post("/api/system/restart")
def api_restart():
    """Khởi động lại để chạy code mới. Chờ việc đang làm (dựng video, đăng bài, Chrome đang mở) xong rồi mới làm."""
    if not UPD.busy:
        UPD.pending = "reload"
        threading.Thread(target=UPD.run_now, args=("reload",), daemon=True).start()
    return {"ok": True}


@app.post("/api/system/shutdown")
def api_shutdown():
    import os
    log.info("Tắt phần mềm theo yêu cầu từ trang quản trị.")
    threading.Timer(0.6, lambda: os._exit(0)).start()
    return {"ok": True}


@app.get("/api/meta")
def api_meta():
    return {"chi": [{"i": i, "name": CHI[i], "animal": ANIMAL[i], "emoji": EMOJI[i]} for i in range(12)]}


@app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def api_missing(rest: str):
    raise HTTPException(404, "Chức năng này chưa có trong bản đang chạy. Hãy khởi động lại phần mềm "
                             "(Cài đặt > Hệ thống) để chạy code mới.")


app.mount("/assets", StaticFiles(directory=str(ROOT / "assets")), name="assets")

# Giao diện được nạp vào bộ nhớ lúc khởi động: kéo code mới về thì giao diện vẫn khớp với
# máy chủ đang chạy cho tới khi phần mềm tự khởi động lại.
_MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon",
         ".json": "application/json", ".woff2": "font/woff2"}
STATIC_CACHE = {f.relative_to(STATIC).as_posix(): f.read_bytes() for f in STATIC.rglob("*") if f.is_file()}


@app.get("/{path:path}", include_in_schema=False)
def static_files(path: str):
    from fastapi.responses import Response
    key = path.strip("/") or "index.html"
    if key not in STATIC_CACHE:
        key = "index.html" if "." not in key.rsplit("/", 1)[-1] else None
    if key is None:
        raise HTTPException(404, "Không tìm thấy")
    return Response(STATIC_CACHE[key], media_type=_MIME.get(Path(key).suffix, "application/octet-stream"),
                    headers={"Cache-Control": "no-cache"})


@app.exception_handler(Exception)
async def all_errors(request, exc):
    log.exception("Lỗi API %s", request.url.path)
    return JSONResponse({"detail": str(exc)}, status_code=500)


# ------------------------------------------------------------------ khởi động
def port_busy(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def replace_old_instance(url, port):
    """Bấm AppTuVi.bat khi phần mềm đang chạy code cũ: tắt bản cũ để bản mới (code trên ổ đĩa) chạy thay."""
    import urllib.request
    try:
        with urllib.request.urlopen(url + "/api/status", timeout=8) as r:
            st = json.loads(r.read().decode("utf-8"))
    except Exception:
        return False
    if st.get("build") == updater.code_fingerprint():
        return False
    print("Đang tắt bản AppTuVi cũ để chạy bản mới...")
    try:
        urllib.request.urlopen(urllib.request.Request(url + "/api/system/shutdown", data=b"", method="POST"), timeout=8)
    except Exception:
        pass
    for _ in range(30):
        if not port_busy(port):
            time.sleep(1)
            return True
        time.sleep(1)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--auto", action="store_true", help="bật chế độ tự động ngay khi mở")
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--restart", action="store_true", help="chờ bản cũ tắt hẳn rồi mới mở")
    a = ap.parse_args()
    url = f"http://127.0.0.1:{a.port}"
    if a.restart:
        for _ in range(60):
            if not port_busy(a.port):
                break
            time.sleep(1)
    if port_busy(a.port) and replace_old_instance(url, a.port):
        pass
    if port_busy(a.port):
        print("AppTuVi đang chạy rồi, mở trang quản trị:", url)
        if not a.no_browser:
            webbrowser.open(url)
        return
    core.setup_logging()
    logging.getLogger().addHandler(JobLogHandler())
    core.migrate_user_config()
    UPD.started_sha = updater.head_sha()
    UPD.started_fp = updater.code_fingerprint()
    threading.Thread(target=UPD.loop, daemon=True, name="updater").start()
    threading.Thread(target=cleanup_loop, daemon=True, name="cleanup").start()
    threading.Thread(target=REPORTER.loop, daemon=True, name="telegram-report").start()
    threading.Thread(target=phone.WATCHER.loop, daemon=True, name="phone-telegram").start()
    for noisy in ("uvicorn.access",):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    if a.auto or core.load_state().get("autorun"):
        SCHED.start()
    if not a.no_browser:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    print(f"\n  Trang quản trị AppTuVi: {url}\n  Đóng cửa sổ này sẽ tắt phần mềm.\n")
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
