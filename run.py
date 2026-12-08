"""AppTuVi – tự tìm chủ đề tử vi, làm video có giọng đọc VieNeu-TTS và đăng TikTok theo giờ vàng.

Các lệnh:
  python run.py check                     kiểm tra cài đặt
  python run.py login                     mở Chrome để đăng nhập TikTok (1 lần)
  python run.py voices                    xem danh sách giọng VieNeu-TTS
  python run.py trends                    xem chủ đề tử vi đang hot
  python run.py make ngay [--date 2026-12-09] [--label "HÔM NAY"]
  python run.py make thang --chi Ngo --month 2027-01
  python run.py produce                   làm cả lô video của hôm nay (theo config)
  python run.py post --id 3 | --file video.mp4 --caption "..."
  python run.py list                      xem hàng đợi
  python run.py serve                     chạy tự động: làm video + đăng theo giờ vàng
"""
import argparse
import datetime as dt
import logging
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tuvi import llm, scriptgen, store as store_mod, trends  # noqa: E402
from tuvi.knowledge import CHI, chi_index  # noqa: E402

log = logging.getLogger("apptuvi")


def setup_logging():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    (ROOT / "logs").mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fh = logging.FileHandler(ROOT / "logs" / "apptuvi.log", encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    root.addHandler(fh)
    root.addHandler(sh)


def load_cfg():
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_store(cfg):
    return store_mod.Store(ROOT / cfg.get("database", "data/apptuvi.db"))


_tts = None


def get_tts(cfg):
    global _tts
    if _tts is None:
        from tuvi.audio import TTS
        log.info("Đang nạp VieNeu-TTS (lần đầu sẽ tải model, hơi lâu)...")
        _tts = TTS(cfg.get("tts", {}))
    return _tts


def vcfg(cfg):
    v = dict(cfg.get("video", {}))
    if not v.get("workers"):
        v["workers"] = None
    return v


def build_and_render(cfg, script, out_dir, trend_note=""):
    from tuvi.composer import make_video
    script = llm.polish(script, cfg.get("llm", {}), trend_note)
    out = Path(out_dir) / f"{script['key']}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    path, dur = make_video(script, get_tts(cfg), out, vcfg(cfg), channel=cfg.get("channel_name", ""))
    return script, path, dur


# ------------------------------------------------------------------ sản xuất hằng ngày
def produce(cfg, st, day=None, force=False):
    day = day or dt.date.today()
    dkey = day.isoformat()
    if st.produced(dkey) and not force:
        log.info("Hôm nay đã làm video rồi.")
        return
    plan = cfg.get("plan", {})
    out_dir = ROOT / cfg.get("output_dir", "output") / dkey
    report = {}
    if cfg.get("trends", {}).get("enabled", True):
        log.info("Đang tìm chủ đề tử vi hot...")
        report = trends.gather(cfg["trends"].get("queries", ["tử vi"]))
        log.info("Con giáp được nhắc nhiều: %s", [(CHI[c], n) for c, n in report.get("chi_rank", [])[:6]])
    trend_note = "; ".join(report.get("titles", [])[:8])
    d0 = dt.datetime.combine(day, dt.time(0, 0))
    jobs = []
    if plan.get("day_today", True):
        jobs.append((scriptgen.build_day_script(day, "HÔM NAY"), d0, d0.replace(hour=15), 1))
    if plan.get("day_tomorrow", True):
        jobs.append((scriptgen.build_day_script(day + dt.timedelta(days=1), "NGÀY MAI"),
                     d0.replace(hour=17), d0.replace(hour=23, minute=59), 2))
    n = int(plan.get("trending_tuoi", 0))
    if n:
        y, m = (day.year, day.month) if day.day <= 20 else ((day.year + (day.month == 12)), day.month % 12 + 1)
        picked = []
        for c in trends.pick_chi(report, 12, day=day):
            sc = scriptgen.build_month_script(c, y, m)
            if not st.has_key(sc["key"]):
                picked.append(sc)
            if len(picked) >= n:
                break
        for sc in picked:
            jobs.append((sc, d0, d0 + dt.timedelta(days=2, hours=23, minutes=59), 3))
    for script, nb, exp, pr in jobs:
        if st.has_key(script["key"]) and not force:
            log.info("Bỏ qua (đã có): %s", script["title"])
            continue
        try:
            log.info("=== Làm video: %s", script["title"])
            script, path, dur = build_and_render(cfg, script, out_dir, trend_note)
            st.add_video(script, path, dur, nb, exp, pr)
        except Exception:
            log.exception("Lỗi khi làm video %s", script["title"])
    st.mark_produced(dkey, {"chi_rank": report.get("chi_rank"), "titles": report.get("titles", [])[:30]})


# ------------------------------------------------------------------ đăng
def post_row(cfg, st, row):
    from tuvi import tiktok
    import json
    tcfg = cfg.get("tiktok", {})
    if not Path(row["path"]).exists():
        st.mark(row["id"], "failed", "Không thấy file video")
        return False
    st.mark(row["id"], "posting")
    ok, msg = tiktok.upload(row["path"], row["caption"], json.loads(row["hashtags"] or "[]"),
                            ROOT / tcfg.get("profile_dir", "chrome_profiles/tiktok_main"),
                            headless=tcfg.get("headless", False), mode=tcfg.get("mode", "post"),
                            ai_label=tcfg.get("ai_label", True), shots_dir=ROOT / "logs")
    if ok:
        st.mark(row["id"], "posted")
        log.info("ĐÃ ĐĂNG: %s", row["title"])
    else:
        fresh = st.get(row["id"])
        st.mark(row["id"], "failed" if fresh["attempts"] >= 1 else "ready", msg)
    return ok


def serve(cfg, st):
    sch = cfg.get("schedule", {})
    produce_at = dt.time.fromisoformat(sch.get("produce_at", "04:30"))
    hours = [dt.time.fromisoformat(h) for h in sch.get("golden_hours", [])]
    window = dt.timedelta(minutes=int(sch.get("window_minutes", 45)))
    log.info("Chạy tự động. Làm video lúc %s, đăng lúc %s. Nhấn Ctrl+C để dừng.",
             produce_at.strftime("%H:%M"), ", ".join(h.strftime("%H:%M") for h in hours))
    while True:
        try:
            now = dt.datetime.now()
            today = now.date()
            if now.time() >= produce_at and not st.produced(today.isoformat()):
                produce(cfg, st, today)
            for h in hours:
                slot = dt.datetime.combine(today, h)
                key = h.strftime("%H:%M")
                if st.slot_done(today.isoformat(), key):
                    continue
                if now > slot + window:
                    st.mark_slot(today.isoformat(), key, "missed")
                elif now >= slot:
                    row = st.next_ready(now)
                    if not row:
                        st.mark_slot(today.isoformat(), key, "empty", note="Không có video sẵn sàng")
                        log.info("Giờ vàng %s: không có video sẵn sàng", key)
                    elif not cfg.get("tiktok", {}).get("enabled", True):
                        st.mark_slot(today.isoformat(), key, "skipped", row["id"], "tiktok.enabled = false")
                    else:
                        log.info("Giờ vàng %s: đăng '%s'", key, row["title"])
                        ok = post_row(cfg, st, row)
                        st.mark_slot(today.isoformat(), key, "posted" if ok else "failed", row["id"])
        except KeyboardInterrupt:
            raise
        except Exception:
            log.exception("Lỗi vòng lặp")
        time.sleep(30)


# ------------------------------------------------------------------ CLI
def main():
    setup_logging()
    ap = argparse.ArgumentParser(description="AppTuVi")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("login")
    sub.add_parser("voices")
    sub.add_parser("trends")
    sub.add_parser("list")
    sub.add_parser("serve")
    p = sub.add_parser("produce")
    p.add_argument("--force", action="store_true")
    m = sub.add_parser("make")
    m.add_argument("kind", choices=["ngay", "thang"])
    m.add_argument("--date", help="YYYY-MM-DD (video ngày)")
    m.add_argument("--label", default="HÔM NAY", help='"HÔM NAY" hoặc "NGÀY MAI"')
    m.add_argument("--chi", help="Con giáp: Ty, Suu, Dan, Mao, Thin, Ti(Tỵ), Ngo, Mui, Than, Dau, Tuat, Hoi")
    m.add_argument("--month", help="YYYY-MM (video tháng)")
    m.add_argument("--no-llm", action="store_true")
    m.add_argument("--queue", action="store_true", help="đưa vào hàng đợi đăng")
    q = sub.add_parser("post")
    q.add_argument("--id", type=int)
    q.add_argument("--file")
    q.add_argument("--caption", default="")
    q.add_argument("--tags", default="#tuvi #congiap #phongthuy")
    a = ap.parse_args()
    cfg = load_cfg()

    if a.cmd == "check":
        from tuvi import render
        print("ffmpeg:", render.ffmpeg_exe())
        for f in [render.LORA, render.MONT, render.CJK]:
            print("font:", f, "OK" if Path(f).exists() else "THIẾU")
        try:
            import vieneu  # noqa
            print("VieNeu-TTS: đã cài")
        except Exception as e:
            print("VieNeu-TTS: CHƯA cài –", e)
        try:
            import playwright  # noqa
            print("Playwright: đã cài")
        except Exception:
            print("Playwright: CHƯA cài")
    elif a.cmd == "login":
        from tuvi import tiktok
        tiktok.login(ROOT / cfg["tiktok"]["profile_dir"])
    elif a.cmd == "voices":
        for label, vid in get_tts(cfg).voices():
            print(f"  {vid:<16} {label}")
    elif a.cmd == "trends":
        r = trends.gather(cfg["trends"].get("queries", ["tử vi"]))
        print("Con giáp được nhắc nhiều:", [(CHI[c], n) for c, n in r["chi_rank"]])
        print("Gợi ý tìm kiếm:", r["suggestions"][:15])
        print("Tiêu đề tin mới:")
        for t in r["titles"][:20]:
            print("  -", t)
    elif a.cmd == "list":
        for r in get_store(cfg).listing():
            print(f"#{r['id']:<4} {r['status']:<8} {r['title']:<45} từ {r['not_before'][5:16]} đến {r['expires_at'][5:16]}"
                  + (f"  lỗi: {r['error'][:60]}" if r["error"] else ""))
    elif a.cmd == "produce":
        produce(cfg, get_store(cfg), force=a.force)
    elif a.cmd == "make":
        if a.no_llm:
            cfg["llm"] = {"provider": "none"}
        if a.kind == "ngay":
            d = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
            script = scriptgen.build_day_script(d, a.label.upper())
        else:
            if not a.chi:
                ap.error("cần --chi")
            y, mth = (map(int, a.month.split("-")) if a.month else (dt.date.today().year, dt.date.today().month))
            script = scriptgen.build_month_script(chi_index(a.chi), y, mth)
        script, path, dur = build_and_render(cfg, script, ROOT / cfg.get("output_dir", "output") / "thu_cong")
        print("Video:", path)
        if a.queue:
            n = dt.datetime.now()
            get_store(cfg).add_video(script, path, dur, n, n + dt.timedelta(days=3), 4)
            print("Đã đưa vào hàng đợi.")
    elif a.cmd == "post":
        st = get_store(cfg)
        if a.id:
            row = st.get(a.id)
            if not row:
                sys.exit("Không có video id này")
            post_row(cfg, st, row)
        elif a.file:
            from tuvi import tiktok
            ok, msg = tiktok.upload(a.file, a.caption, a.tags.split(), ROOT / cfg["tiktok"]["profile_dir"],
                                    headless=cfg["tiktok"].get("headless", False), mode=cfg["tiktok"].get("mode", "post"),
                                    ai_label=cfg["tiktok"].get("ai_label", True), shots_dir=ROOT / "logs")
            print(ok, msg)
    elif a.cmd == "serve":
        serve(cfg, get_store(cfg))


if __name__ == "__main__":
    main()
