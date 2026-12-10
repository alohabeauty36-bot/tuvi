"""Lõi điều khiển dùng chung cho dòng lệnh (run.py) và trang quản trị (tuvi/web)."""
import datetime as dt
import json
import logging
import sys
import threading
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent

from . import accounts as accounts_mod, agent, llm, scriptgen, store as store_mod, trends  # noqa: E402
from .knowledge import CHI  # noqa: E402

log = logging.getLogger("apptuvi")
RENDER_LOCK = threading.RLock()   # mỗi lúc chỉ dựng 1 video (đỡ quá tải CPU)
BROWSER_LOCK = threading.RLock()  # mỗi lúc chỉ mở 1 Chrome
PRODUCE_LOCK = threading.Lock()   # không chạy 2 lô làm video cùng lúc
_acc_locks = {}
_acc_locks_guard = threading.Lock()


def account_lock(name):
    """Mỗi tài khoản 1 khóa: Chrome profile chỉ mở được 1 nơi một lúc (đăng tự động / đăng nhập / mở tay)."""
    with _acc_locks_guard:
        return _acc_locks.setdefault(name, threading.Lock())


def account_busy(name):
    return account_lock(name).locked()


def setup_logging():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    (ROOT / "logs").mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    if getattr(root, "_apptuvi", False):
        return
    root._apptuvi = True
    # thư viện tải model/HTTP ghi rất nhiều dòng không cần thiết
    for name in ("httpx", "httpx2", "httpcore", "urllib3", "filelock", "huggingface_hub", "hpack"):
        logging.getLogger(name).setLevel(logging.WARNING)
    logging.getLogger("huggingface_hub.utils._http").setLevel(logging.ERROR)
    # Windows: trình duyệt ngắt kết nối khi xem video -> lỗi 10054 vô hại
    logging.getLogger("asyncio").addFilter(
        lambda r: not (r.exc_info and isinstance(r.exc_info[1], (ConnectionResetError, ConnectionAbortedError))))
    fh = logging.FileHandler(ROOT / "logs" / "apptuvi.log", encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    root.addHandler(fh)
    root.addHandler(sh)


def _secrets_path():
    return ROOT / "data" / "secrets.json"


def settings_path():
    """Cài đặt người dùng sửa trên trang quản trị (không nằm trong Git, cập nhật code không ghi đè)."""
    return ROOT / "data" / "settings.yaml"


def _deep_merge(a, b):
    out = dict(a)
    for k, v in (b or {}).items():
        out[k] = _deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def load_cfg():
    """config.yaml = giá trị mặc định (đi theo code); data/settings.yaml = cài đặt của người dùng."""
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    sp = settings_path()
    if sp.exists():
        try:
            cfg = _deep_merge(cfg, yaml.safe_load(sp.read_text(encoding="utf-8")) or {})
        except Exception as e:
            log.warning("Không đọc được %s: %s", sp, e)
    try:  # API key cất riêng trong data/ (không đưa lên Git)
        sec = json.loads(_secrets_path().read_text(encoding="utf-8"))
        if sec.get("llm_api_key"):
            cfg.setdefault("llm", {})["api_key"] = sec["llm_api_key"]
        if sec.get("telegram_bot_token"):
            cfg.setdefault("telegram", {})["bot_token"] = sec["telegram_bot_token"]
    except Exception:
        pass
    return cfg


def migrate_user_config():
    """Bản cũ ghi cài đặt thẳng vào config.yaml (file nằm trong Git) -> chuyển sang data/settings.yaml
    rồi trả config.yaml về bản gốc, để git pull / tự cập nhật không bị xung đột."""
    import shutil
    import subprocess
    if settings_path().exists() or not (ROOT / ".git").exists() or not shutil.which("git"):
        return False
    try:
        r = subprocess.run(["git", "diff", "--quiet", "--", "config.yaml"], cwd=ROOT, capture_output=True)
        if r.returncode != 1:
            return False
        settings_path().parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / "config.yaml", settings_path())
        subprocess.run(["git", "checkout", "--", "config.yaml"], cwd=ROOT, capture_output=True)
        log.info("Đã chuyển cài đặt của bạn sang data/settings.yaml.")
        return True
    except Exception as e:
        log.warning("Không chuyển được cài đặt cũ: %s", e)
        return False


def get_store(cfg):
    return store_mod.Store(ROOT / cfg.get("database", "data/apptuvi.db"))


_tts = None
_tts_cfg = None
_tts_lock = threading.Lock()


def get_tts(cfg):
    """Nạp VieNeu-TTS 1 lần; nạp lại nếu phần cài đặt giọng đọc thay đổi."""
    global _tts, _tts_cfg
    want = {k: (cfg.get("tts", {}) or {}).get(k) for k in ("engine", "mode", "ref_audio")}
    with _tts_lock:
        if _tts is None or want != _tts_cfg:
            from .audio import TTS
            log.info("Đang nạp VieNeu-TTS (lần đầu sẽ tải model, hơi lâu)...")
            _tts = TTS(cfg.get("tts", {}))
            _tts_cfg = want
        return _tts


def vcfg(cfg, acc=None):
    v = dict(cfg.get("video", {}))
    if not v.get("workers"):
        v["workers"] = None
    if acc and acc.get("style"):
        v["style"] = acc["style"]
    return v


def get_accounts(cfg):
    return accounts_mod.load(ROOT, cfg)


def build_and_render(cfg, script, out_dir, trend_note="", acc=None):
    with RENDER_LOCK:
        return _build_and_render(cfg, script, out_dir, trend_note, acc)


def _build_and_render(cfg, script, out_dir, trend_note="", acc=None):
    from .composer import make_video
    from . import cta
    style = vcfg(cfg, acc).get("style")
    if agent.enabled(cfg):  # Agent Claude viết kịch bản theo trend (thay cho bước "viết lại câu chữ")
        script = agent.write_script(script, cfg, style=style)
    else:
        script = llm.polish(script, cfg.get("llm", {}), trend_note, style=style)
    out = Path(out_dir) / f"{script['key']}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    channel = (acc or {}).get("channel_name", cfg.get("channel_name", ""))
    script = cta.apply(script, cfg, acc, channel)
    voice = (acc or {}).get("voice") or None
    path, dur = make_video(script, get_tts(cfg), out, vcfg(cfg, acc), channel=channel, voice=voice)
    return script, path, dur


# ------------------------------------------------------------------ sản xuất hằng ngày
def account_jobs(acc, day, report, used_chi, st):
    """Danh sách video cần làm cho 1 tài khoản: (script, not_before, expires, priority)."""
    name = acc["name"]
    d0 = dt.datetime.combine(day, dt.time(0, 0))
    jobs = []

    def tag(sc):
        sc["key"] = f"{name}-{sc['key']}"
        return sc

    if "ngay_homnay" in acc["content"]:
        jobs.append((tag(scriptgen.build_day_script(day, "HÔM NAY", salt=name)), d0, d0.replace(hour=15), 1))
    if "ngay_mai" in acc["content"]:
        jobs.append((tag(scriptgen.build_day_script(day + dt.timedelta(days=1), "NGÀY MAI", salt=name)),
                     d0.replace(hour=17), d0.replace(hour=23, minute=59), 2))
    n = int(acc.get("tuoi_count", 0)) if "tuoi" in acc["content"] else 0
    if n:
        y, m = (day.year, day.month) if day.day <= 20 else ((day.year + (day.month == 12)), day.month % 12 + 1)
        picked = []
        ranked = trends.pick_chi(report, 12, day=day)
        # ưu tiên con giáp chưa tài khoản nào làm hôm nay
        for c in [c for c in ranked if c not in used_chi] + [c for c in ranked if c in used_chi]:
            sc = tag(scriptgen.build_month_script(c, y, m, salt=name))
            if not st.has_key(sc["key"]):
                picked.append(sc)
                used_chi.add(c)
            if len(picked) >= n:
                break
        if len(picked) < n:
            log.info("[%s] Đã làm đủ 12 con giáp cho tháng %d/%d, hôm nay chỉ làm thêm %d video tuổi.",
                     name, m, y, len(picked))
        for sc in picked:
            jobs.append((sc, d0, d0 + dt.timedelta(days=2, hours=23, minutes=59), 3))
    return jobs


def produce(cfg, st, day=None, force=False, only=None):
    with PRODUCE_LOCK:
        return _produce(cfg, st, day, force, only)


def _produce(cfg, st, day=None, force=False, only=None):
    day = day or dt.date.today()
    accs = [a for a in get_accounts(cfg) if a["enabled"] and (only is None or a["name"] == only)]
    todo = [a for a in accs if force or not st.produced(f"{day.isoformat()}|{a['name']}")]
    if not todo:
        log.info("Hôm nay đã làm video cho tất cả tài khoản rồi.")
        return
    report = {}
    if cfg.get("trends", {}).get("enabled", True):
        log.info("Đang tìm chủ đề tử vi hot...")
        report = trends.gather(cfg["trends"].get("queries", ["tử vi"]))
        log.info("Con giáp được nhắc nhiều: %s", [(CHI[c], n) for c, n in report.get("chi_rank", [])[:6]])
    if agent.enabled(cfg) and cfg.get("trends", {}).get("enabled", True):
        try:
            log.info("Agent Claude đang tìm trend tử vi hôm nay...")
            found = agent.find_trends(cfg, report)
            report = agent.boost_report(report, found)
            log.info("Claude thấy đang hot: %s", ", ".join(found["brief"].get("hot_chi", [])) or "(không rõ con giáp)")
        except Exception as e:
            log.warning("Agent Claude tìm trend thất bại, dùng nguồn miễn phí: %s", e)
    trend_note = "; ".join(report.get("titles", [])[:8])
    used_chi = set()
    for acc in todo:
        out_dir = ROOT / cfg.get("output_dir", "output") / day.isoformat() / acc["name"]
        for script, nb, exp, pr in account_jobs(acc, day, report, used_chi, st):
            if st.has_key(script["key"]) and not force:
                log.info("[%s] Bỏ qua (đã có): %s", acc["name"], script["title"])
                continue
            try:
                log.info("=== [%s] Làm video: %s", acc["name"], script["title"])
                script, path, dur = build_and_render(cfg, script, out_dir, trend_note, acc)
                st.add_video(script, path, dur, nb, exp, pr, account=acc["name"])
            except Exception:
                log.exception("[%s] Lỗi khi làm video %s", acc["name"], script["title"])
        st.mark_produced(f"{day.isoformat()}|{acc['name']}",
                         {"chi_rank": report.get("chi_rank"), "titles": report.get("titles", [])[:30]})


# ------------------------------------------------------------------ trạng thái (data/state.json)
_state_lock = threading.Lock()


def state_path():
    return ROOT / "data" / "state.json"


def load_state():
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except Exception:
        return {"autorun": False, "accounts": {}}


def update_state(fn):
    with _state_lock:
        st = load_state()
        fn(st)
        state_path().parent.mkdir(parents=True, exist_ok=True)
        state_path().write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
        return st


def set_account_state(name, **kw):
    def f(st):
        st.setdefault("accounts", {}).setdefault(name, {}).update(kw)
    return update_state(f)


def account_state(name):
    return load_state().get("accounts", {}).get(name, {})


def is_logged_in(acc):
    s = account_state(acc["name"]).get("login")
    if s in ("ok", "expired"):
        return s == "ok"
    return accounts_mod.logged_in(acc)


# ------------------------------------------------------------------ cấu hình (đọc/ghi từ trang quản trị)
def save_cfg(cfg):
    import copy
    cfg = copy.deepcopy(cfg)
    key = (cfg.get("llm", {}) or {}).pop("api_key", "") or ""
    cfg.setdefault("llm", {})["api_key"] = ""
    tg_token = (cfg.get("telegram", {}) or {}).pop("bot_token", None)
    if isinstance(cfg.get("telegram"), dict):
        cfg["telegram"]["bot_token"] = ""
    _secrets_path().parent.mkdir(parents=True, exist_ok=True)
    try:
        sec = json.loads(_secrets_path().read_text(encoding="utf-8"))
    except Exception:
        sec = {}
    sec["llm_api_key"] = key
    if tg_token is not None:
        sec["telegram_bot_token"] = str(tg_token).strip()
    _secrets_path().write_text(json.dumps(sec), encoding="utf-8")
    txt = "# Cài đặt của bạn, do trang quản trị ghi. Giá trị mặc định nằm trong config.yaml.\n" + \
          yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, default_flow_style=False)
    settings_path().parent.mkdir(parents=True, exist_ok=True)
    settings_path().write_text(txt, encoding="utf-8")


ACCOUNT_KEYS = ["name", "enabled", "channel_name", "proxy", "golden_hours", "content", "tuoi_count", "voice",
                "style", "mode", "cta", "device"]


def load_accounts_raw():
    p = ROOT / "accounts.yaml"
    if not p.exists():
        return []
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    return data.get("accounts") or []


def save_accounts_raw(items):
    clean = []
    for a in items:
        clean.append({k: a[k] for k in ACCOUNT_KEYS if k in a})
    txt = "# Danh sách tài khoản TikTok. Nên sửa trong trang quản trị (Tài khoản).\n" + \
          yaml.safe_dump({"accounts": clean}, allow_unicode=True, sort_keys=False, default_flow_style=None)
    (ROOT / "accounts.yaml").write_text(txt, encoding="utf-8")


def voice_presets(mode="v3turbo"):
    """Danh sách giọng có sẵn của VieNeu (đọc từ gói cài đặt, không cần nạp model)."""
    try:
        import importlib.resources as ir
        f = ir.files("vieneu") / "assets" / ("voices_v3_nano.json" if mode == "v3nano" else "voices_v3_turbo.json")
        data = json.loads(f.read_text(encoding="utf-8"))
        return [{"id": k, "gender": v.get("gender", ""), "desc": v.get("description", "")}
                for k, v in data.get("presets", {}).items()]
    except Exception:
        names = [("Thiền Tâm Đức", "male", "Nam · Bắc · kể chuyện"), ("Thiện Minh", "male", "Nam · Bắc · kể chuyện"),
                 ("Thanh Bình", "male", "Nam · Bắc · kể chuyện"), ("Thái Sơn", "male", "Nam · Nam · kể chuyện"),
                 ("Ngọc Linh", "female", "Nữ · Bắc · kể chuyện"), ("Thục Đoan", "female", "Nữ · Nam · kể chuyện"),
                 ("Mai Anh", "female", "Nữ · Bắc · tin tức"), ("Minh Đức", "male", "Nam · Bắc · tin tức")]
        return [{"id": n, "gender": g, "desc": d} for n, g, d in names]


# ------------------------------------------------------------------ đăng
def post_row(cfg, st, row, acc):
    from . import phone, tiktok
    if phone.is_phone(acc):  # tài khoản đăng bằng điện thoại: gửi video sang app Android qua Telegram
        ok, _msg = phone.send_job(cfg, st, row, acc)
        return ok
    if not Path(row["path"]).exists():
        st.mark(row["id"], "failed", "Không thấy file video")
        return False
    lk = account_lock(acc["name"])
    if not lk.acquire(timeout=120):
        log.warning("[%s] Chrome của tài khoản đang được mở, chưa đăng được.", acc["name"])
        return False
    try:
        with BROWSER_LOCK:
            st.mark(row["id"], "posting")
            ok, msg = tiktok.upload(row["path"], row["caption"], json.loads(row["hashtags"] or "[]"),
                                    acc["profile_dir"], headless=acc.get("headless", False),
                                    mode=acc.get("mode", "post"), ai_label=acc.get("ai_label", True),
                                    shots_dir=ROOT / "logs", proxy=acc["proxy_cfg"])
    finally:
        lk.release()
    if ok:
        st.mark(row["id"], "posted")
        set_account_state(acc["name"], login="ok", last_post=dt.datetime.now().isoformat(timespec="seconds"))
        log.info("[%s] ĐÃ ĐĂNG: %s", acc["name"], row["title"])
    else:
        if "Chưa đăng nhập" in (msg or ""):
            set_account_state(acc["name"], login="expired")
        from . import report
        report.notify(cfg, f"⚠️ <b>{report.esc(acc['name'])}</b>: đăng video lỗi\n{report.esc(row['title'])}\n"
                           f"{report.esc((msg or 'Không rõ lý do')[:300])}")
        fresh = st.get(row["id"])
        st.mark(row["id"], "failed" if fresh["attempts"] >= 1 else "ready", msg)
    return ok


# ------------------------------------------------------------------ dọn ổ đĩa
def _fmt_size(n):
    return f"{n / 1024 ** 3:.2f} GB" if n >= 1024 ** 3 else f"{n / 1024 ** 2:.1f} MB"


def cleanup_posted(cfg, st, now=None):
    """Xóa file video ĐÃ ĐĂNG THÀNH CÔNG sau `storage.delete_after_hours` giờ (mặc định 24).

    Chỉ xóa video có trạng thái 'posted' (TikTok đã nhận). Video chờ đăng, lỗi, hết hạn, lưu riêng
    đều giữ nguyên. Dòng trong lịch sử vẫn giữ, giao diện hiện "File video đã bị xóa".
    Chỉ xóa file nằm trong thư mục output (an toàn nếu đường dẫn lạ). Trả về (số file, số byte).
    """
    sc = cfg.get("storage", {}) or {}
    if not sc.get("delete_posted", True):
        return 0, 0
    try:
        hours = max(0.0, float(sc.get("delete_after_hours", 24)))
    except (TypeError, ValueError):
        hours = 24.0
    out_root = (ROOT / cfg.get("output_dir", "output")).resolve()
    cutoff = (now or dt.datetime.now()) - dt.timedelta(hours=hours)
    count, freed = 0, 0
    for r in st.posted_before(cutoff):
        p = Path(r["path"])
        try:
            rp = p.resolve()
        except OSError:
            continue
        if out_root not in rp.parents or not rp.is_file():
            continue
        try:
            size = rp.stat().st_size
            rp.unlink()
        except OSError as e:  # file đang bị mở (vd. đang xem trên trang quản trị) -> lần sau xóa
            log.debug("Chưa xóa được %s: %s", rp, e)
            continue
        (ROOT / "data" / "thumbs" / f"{r['id']}.jpg").unlink(missing_ok=True)
        count, freed = count + 1, freed + size
        # xóa thư mục trống (output/<ngày>/<tài khoản>/), không đụng tới thư mục output gốc
        d = rp.parent
        while d != out_root and out_root in d.parents:
            try:
                d.rmdir()
            except OSError:
                break
            d = d.parent
    if count:
        log.info("Dọn ổ đĩa: đã xóa %d video đã đăng hơn %g giờ, giải phóng %s.", count, hours, _fmt_size(freed))
    return count, freed


def tick(cfg, st, now=None):
    """Một nhịp của chế độ tự động: làm video khi tới giờ, đăng video khi tới giờ vàng."""
    sch = cfg.get("schedule", {})
    produce_at = dt.time.fromisoformat(sch.get("produce_at", "04:30"))
    window = dt.timedelta(minutes=int(sch.get("window_minutes", 45)))
    now = now or dt.datetime.now()
    today = now.date()
    dkey = today.isoformat()
    accs = [a for a in get_accounts(cfg) if a["enabled"]]
    if now.time() >= produce_at:
        produce(cfg, st, today)
    tik_on = cfg.get("tiktok", {}).get("enabled", True)
    for acc in accs:
        for h in acc["golden_hours"]:
            slot = dt.datetime.combine(today, dt.time.fromisoformat(h))
            if st.slot_done(dkey, h, acc["name"]):
                continue
            now = dt.datetime.now()
            if now > slot + window:
                st.mark_slot(dkey, h, "missed", account=acc["name"])
            elif now >= slot:
                if account_busy(acc["name"]) and acc.get("device") != "phone":
                    continue  # bạn đang mở Chrome của tài khoản này -> chờ đóng rồi đăng (nếu còn trong khung giờ)
                row = st.next_ready(now, acc["name"])
                if not row:
                    st.mark_slot(dkey, h, "empty", note="Không có video sẵn sàng", account=acc["name"])
                    log.info("[%s] Giờ vàng %s: không có video sẵn sàng", acc["name"], h)
                elif not tik_on:
                    st.mark_slot(dkey, h, "skipped", row["id"], "Đang tắt đăng TikTok", account=acc["name"])
                else:
                    log.info("[%s] Giờ vàng %s: đăng '%s'", acc["name"], h, row["title"])
                    ok = post_row(cfg, st, row, acc)
                    done = ("sent" if acc.get("device") == "phone" else "posted") if ok else "failed"
                    st.mark_slot(dkey, h, done, row["id"], account=acc["name"])
                    time.sleep(5)


def serve(cfg, st):
    accs = [a for a in get_accounts(cfg) if a["enabled"]]
    log.info("Chạy tự động %d tài khoản. Nhấn Ctrl+C để dừng.", len(accs))
    for a in accs:
        log.info("  [%s] đăng lúc %s%s%s", a["name"], ", ".join(a["golden_hours"]),
                 " · có proxy" if a["proxy_cfg"] else "", "" if is_logged_in(a) else "  (CHƯA ĐĂNG NHẬP!)")
    while True:
        try:
            tick(load_cfg(), st)
        except KeyboardInterrupt:
            raise
        except Exception:
            log.exception("Lỗi vòng lặp")
        time.sleep(30)


# ------------------------------------------------------------------ đăng nhập, proxy
def login_account(acc, cancel=None):
    """Mở Chrome của tài khoản, chờ người dùng đăng nhập xong thì tự đóng. Trả về True nếu thành công."""
    from . import tiktok
    lk = account_lock(acc["name"])
    if not lk.acquire(blocking=False):
        raise RuntimeError(f"Chrome của {acc['name']} đang mở. Hãy đóng cửa sổ đó trước.")
    info = {}
    try:
        ok = tiktok.login_wait(acc["profile_dir"], proxy=acc["proxy_cfg"], name=acc["name"], cancel=cancel,
                               info_out=info)
    finally:
        lk.release()
    set_account_state(acc["name"], login="ok" if ok else account_state(acc["name"]).get("login"),
                      login_checked=dt.datetime.now().isoformat(timespec="seconds"))
    if ok and info:
        save_profile_info(acc["name"], info)
    return ok


def avatar_path(name):
    return ROOT / "data" / "avatars" / f"{name}.jpg"


def save_profile_info(name, info):
    """Lưu thông tin kênh TikTok lấy được và điền @id vào ô Tên kênh của tài khoản."""
    info = dict(info)
    img = info.pop("avatar_bytes", None)
    if img:
        try:
            from io import BytesIO
            from PIL import Image
            p = avatar_path(name)
            p.parent.mkdir(parents=True, exist_ok=True)
            Image.open(BytesIO(img)).convert("RGB").resize((200, 200), Image.LANCZOS).save(p, quality=90)
            info["has_avatar"] = True
        except Exception as e:
            log.warning("[%s] Không lưu được ảnh đại diện: %s", name, e)
    info.pop("avatar", None)  # link ảnh của TikTok hết hạn sau vài ngày, chỉ giữ ảnh đã tải về
    info["updated_at"] = dt.datetime.now().isoformat(timespec="seconds")
    set_account_state(name, tiktok=info, login="ok")
    from . import report
    report.record_snapshot(name, info)
    handle = "@" + info["unique_id"]
    items = load_accounts_raw()
    for a in items:
        if a.get("name") == name and a.get("channel_name") != handle:
            a["channel_name"] = handle
            save_accounts_raw(items)
            log.info("[%s] Đã điền tên kênh: %s", name, handle)
            break
    log.info("[%s] Kênh %s (%s): %s follower, %s lượt thích, %s video.", name, handle, info.get("nickname", ""),
             info.get("followers", "?"), info.get("likes", "?"), info.get("videos", "?"))
    return info


def refresh_profile(acc):
    """Lấy lại thông tin kênh TikTok của tài khoản (mở Chrome ẩn, đọc rồi đóng)."""
    from . import tiktok
    lk = account_lock(acc["name"])
    if not lk.acquire(blocking=False):
        raise RuntimeError(f"Chrome của {acc['name']} đang mở hoặc đang đăng video. Thử lại sau.")
    try:
        log.info("[%s] Đang lấy thông tin kênh TikTok...", acc["name"])
        info = tiktok.fetch_profile(acc["profile_dir"], proxy=acc["proxy_cfg"], name=acc["name"])
    finally:
        lk.release()
    if not info:
        set_account_state(acc["name"], login="expired")
        raise RuntimeError(f"{acc['name']} chưa đăng nhập TikTok hoặc phiên đã hết hạn. Hãy đăng nhập lại.")
    return save_profile_info(acc["name"], info)


def open_account(acc, cancel=None, url=None):
    """Mở Chrome riêng của tài khoản để bạn tự xem/duyệt. Trả về khi bạn đóng cửa sổ."""
    from . import tiktok
    lk = account_lock(acc["name"])
    if not lk.acquire(blocking=False):
        raise RuntimeError(f"Chrome của {acc['name']} đang được dùng (đang đăng video hoặc đang mở). Thử lại sau.")
    try:
        logged = tiktok.open_profile(acc["profile_dir"], proxy=acc["proxy_cfg"], name=acc["name"],
                                     url=url or tiktok.STUDIO_URL, cancel=cancel)
    finally:
        lk.release()
    if logged is not None:
        set_account_state(acc["name"], login="ok" if logged else "expired",
                          login_checked=dt.datetime.now().isoformat(timespec="seconds"))
    return {"logged_in": logged}


def do_login(cfg, account=None, missing=False):
    accs = get_accounts(cfg)
    if missing:
        targets = [a for a in accs if a["enabled"] and not is_logged_in(a)]
        if not targets:
            print("Tất cả tài khoản đều đã đăng nhập.")
    elif account:
        targets = [accounts_mod.find(accs, account)]
    else:
        print("\nChọn tài khoản cần đăng nhập:")
        for i, a in enumerate(accs, 1):
            print(f"  {i}. {a['name']:<14} {'đã đăng nhập' if is_logged_in(a) else 'CHƯA đăng nhập'}")
        k = input("Nhập số: ").strip()
        if not k.isdigit() or not 1 <= int(k) <= len(accs):
            return
        targets = [accs[int(k) - 1]]
    for a in targets:
        print(f"\n===== Đăng nhập tài khoản: {a['name']} – đăng nhập trên cửa sổ Chrome vừa mở =====")
        print("Đã lưu đăng nhập." if login_account(a) else "Chưa đăng nhập được.")


def check_proxy(acc, save=True):
    import requests
    px = accounts_mod.proxy_for_requests(acc["proxy_cfg"])
    res = {"proxy": bool(px), "checked": dt.datetime.now().isoformat(timespec="seconds")}
    try:
        try:
            j = requests.get("https://ipinfo.io/json", proxies=px, timeout=15).json()
            res.update(ok=True, ip=j.get("ip"), country=j.get("country", ""), city=j.get("city", ""), org=j.get("org", ""))
        except Exception:
            ip = requests.get("https://api.ipify.org?format=json", proxies=px, timeout=15).json()["ip"]
            res.update(ok=True, ip=ip, country="", city="", org="")
    except Exception as e:
        res.update(ok=False, error=str(e)[:200])
    if save:
        set_account_state(acc["name"], proxy_check=res)
    return res


def proxy_test(cfg):
    for a in get_accounts(cfg):
        r = check_proxy(a)
        where = f"{r.get('city', '')} {r.get('country', '')}".strip()
        print(f"  {a['name']:<14} {'proxy' if r['proxy'] else 'không proxy'}  ->  "
              + (f"IP {r['ip']} {where}  OK" if r["ok"] else f"LỖI: {r['error']}"))
