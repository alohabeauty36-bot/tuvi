"""AppTuVi – tự tìm chủ đề tử vi, làm video có giọng đọc VieNeu-TTS và đăng TikTok theo giờ vàng.

Các lệnh:
  python run.py check                     kiểm tra cài đặt
  python run.py accounts                  xem danh sách tài khoản (accounts.yaml)
  python run.py login [--account kenh1 | --missing]   đăng nhập TikTok cho từng tài khoản
  python run.py proxy-test                kiểm tra proxy của từng tài khoản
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

from tuvi import accounts as accounts_mod, llm, scriptgen, store as store_mod, trends  # noqa: E402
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
    from tuvi.composer import make_video
    script = llm.polish(script, cfg.get("llm", {}), trend_note)
    out = Path(out_dir) / f"{script['key']}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    channel = (acc or {}).get("channel_name", cfg.get("channel_name", ""))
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


# ------------------------------------------------------------------ đăng
def post_row(cfg, st, row, acc):
    from tuvi import tiktok
    import json
    if not Path(row["path"]).exists():
        st.mark(row["id"], "failed", "Không thấy file video")
        return False
    st.mark(row["id"], "posting")
    ok, msg = tiktok.upload(row["path"], row["caption"], json.loads(row["hashtags"] or "[]"), acc["profile_dir"],
                            headless=acc.get("headless", False), mode=acc.get("mode", "post"),
                            ai_label=acc.get("ai_label", True), shots_dir=ROOT / "logs", proxy=acc["proxy_cfg"])
    if ok:
        st.mark(row["id"], "posted")
        log.info("[%s] ĐÃ ĐĂNG: %s", acc["name"], row["title"])
    else:
        fresh = st.get(row["id"])
        st.mark(row["id"], "failed" if fresh["attempts"] >= 1 else "ready", msg)
    return ok


def serve(cfg, st):
    sch = cfg.get("schedule", {})
    produce_at = dt.time.fromisoformat(sch.get("produce_at", "04:30"))
    window = dt.timedelta(minutes=int(sch.get("window_minutes", 45)))
    accs = [a for a in get_accounts(cfg) if a["enabled"]]
    log.info("Chạy tự động %d tài khoản. Làm video lúc %s. Nhấn Ctrl+C để dừng.", len(accs), produce_at.strftime("%H:%M"))
    for a in accs:
        log.info("  [%s] đăng lúc %s%s%s", a["name"], ", ".join(a["golden_hours"]),
                 " · có proxy" if a["proxy_cfg"] else "", "" if accounts_mod.logged_in(a) else "  (CHƯA ĐĂNG NHẬP!)")
    tik_on = cfg.get("tiktok", {}).get("enabled", True)
    while True:
        try:
            now = dt.datetime.now()
            today = now.date()
            dkey = today.isoformat()
            if now.time() >= produce_at:
                produce(cfg, st, today)
            for acc in accs:
                for h in acc["golden_hours"]:
                    slot = dt.datetime.combine(today, dt.time.fromisoformat(h))
                    if st.slot_done(dkey, h, acc["name"]):
                        continue
                    if now > slot + window:
                        st.mark_slot(dkey, h, "missed", account=acc["name"])
                    elif now >= slot:
                        row = st.next_ready(now, acc["name"])
                        if not row:
                            st.mark_slot(dkey, h, "empty", note="Không có video sẵn sàng", account=acc["name"])
                            log.info("[%s] Giờ vàng %s: không có video sẵn sàng", acc["name"], h)
                        elif not tik_on:
                            st.mark_slot(dkey, h, "skipped", row["id"], "tiktok.enabled = false", account=acc["name"])
                        else:
                            log.info("[%s] Giờ vàng %s: đăng '%s'", acc["name"], h, row["title"])
                            ok = post_row(cfg, st, row, acc)
                            st.mark_slot(dkey, h, "posted" if ok else "failed", row["id"], account=acc["name"])
                            time.sleep(5)
        except KeyboardInterrupt:
            raise
        except Exception:
            log.exception("Lỗi vòng lặp")
        time.sleep(30)


def do_login(cfg, account=None, missing=False):
    from tuvi import tiktok
    accs = get_accounts(cfg)
    if missing:
        targets = [a for a in accs if a["enabled"] and not accounts_mod.logged_in(a)]
        if not targets:
            print("Tất cả tài khoản đều đã đăng nhập.")
    elif account:
        targets = [accounts_mod.find(accs, account)]
    else:
        print("\nChọn tài khoản cần đăng nhập:")
        for i, a in enumerate(accs, 1):
            st = "đã đăng nhập" if accounts_mod.logged_in(a) else "CHƯA đăng nhập"
            print(f"  {i}. {a['name']:<14} {st}{'  · proxy' if a['proxy_cfg'] else ''}")
        k = input("Nhập số: ").strip()
        if not k.isdigit() or not 1 <= int(k) <= len(accs):
            print("Bỏ qua.")
            return
        targets = [accs[int(k) - 1]]
    for a in targets:
        print(f"\n===== Đăng nhập tài khoản: {a['name']} =====")
        tiktok.login(a["profile_dir"], proxy=a["proxy_cfg"], name=a["name"])


def proxy_test(cfg):
    import requests
    for a in get_accounts(cfg):
        px = accounts_mod.proxy_for_requests(a["proxy_cfg"])
        try:
            ip = requests.get("https://api.ipify.org?format=json", proxies=px, timeout=15).json()["ip"]
            print(f"  {a['name']:<14} {'proxy' if px else 'không proxy'}  ->  IP {ip}   OK")
        except Exception as e:
            print(f"  {a['name']:<14} {'proxy' if px else 'không proxy'}  ->  LỖI: {e}")


# ------------------------------------------------------------------ CLI
def main():
    setup_logging()
    ap = argparse.ArgumentParser(description="AppTuVi")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    lg = sub.add_parser("login")
    lg.add_argument("--account", help="tên tài khoản trong accounts.yaml")
    lg.add_argument("--missing", action="store_true", help="đăng nhập lần lượt các tài khoản chưa đăng nhập")
    sub.add_parser("accounts")
    sub.add_parser("proxy-test")
    sub.add_parser("voices")
    sub.add_parser("trends")
    sub.add_parser("list")
    sub.add_parser("serve")
    p = sub.add_parser("produce")
    p.add_argument("--force", action="store_true")
    p.add_argument("--account")
    m = sub.add_parser("make")
    m.add_argument("kind", choices=["ngay", "thang"])
    m.add_argument("--date", help="YYYY-MM-DD (video ngày)")
    m.add_argument("--label", default="HÔM NAY", help='"HÔM NAY" hoặc "NGÀY MAI"')
    m.add_argument("--chi", help="Con giáp: Ty, Suu, Dan, Mao, Thin, Ti(Tỵ), Ngo, Mui, Than, Dau, Tuat, Hoi")
    m.add_argument("--month", help="YYYY-MM (video tháng)")
    m.add_argument("--account", help="làm theo giọng/kiểu của tài khoản này")
    m.add_argument("--no-llm", action="store_true")
    m.add_argument("--queue", action="store_true", help="đưa vào hàng đợi đăng của tài khoản")
    q = sub.add_parser("post")
    q.add_argument("--id", type=int)
    q.add_argument("--file")
    q.add_argument("--account")
    q.add_argument("--caption", default="")
    q.add_argument("--tags", default="#tuvi #congiap #phongthuy")
    a = ap.parse_args()
    cfg = load_cfg()
    try:
        get_accounts(cfg)
    except Exception as e:
        print(f"\n!!! Lỗi trong file accounts.yaml: {e}")
        print("Kiểm tra: thụt lề bằng dấu cách (không dùng Tab), giờ đăng để trong ngoặc kép, tên không dấu.")
        sys.exit(2)

    if a.cmd == "check":
        from tuvi import render
        print("ffmpeg:", render.ffmpeg_exe())
        for f in [render.LORA, render.MONT, render.CJK]:
            print("font:", f, "OK" if Path(f).exists() else "THIẾU")
        for mod, label in (("vieneu", "VieNeu-TTS"), ("playwright", "Playwright")):
            try:
                __import__(mod)
                print(label + ": đã cài")
            except Exception as e:
                print(label + ": CHƯA cài –", e)
        print("Tài khoản:", ", ".join(x["name"] for x in get_accounts(cfg)))
    elif a.cmd == "login":
        do_login(cfg, a.account, a.missing)
    elif a.cmd == "accounts":
        for x in get_accounts(cfg):
            print(f"  {x['name']:<14} {'BẬT' if x['enabled'] else 'tắt':<4} "
                  f"{'đã đăng nhập' if accounts_mod.logged_in(x) else 'CHƯA đăng nhập':<15} "
                  f"{'proxy ' + x['proxy_cfg']['server'] if x['proxy_cfg'] else 'không proxy':<32} "
                  f"giờ: {', '.join(x['golden_hours'])} | {', '.join(x['content'])} | {x['style']} | {x['voice']}")
    elif a.cmd == "proxy-test":
        proxy_test(cfg)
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
            print(f"#{r['id']:<4} {r['account']:<10} {r['status']:<8} {r['title']:<42} "
                  f"từ {r['not_before'][5:16]} đến {r['expires_at'][5:16]}"
                  + (f"  lỗi: {r['error'][:60]}" if r["error"] else ""))
    elif a.cmd == "produce":
        produce(cfg, get_store(cfg), force=a.force, only=a.account)
    elif a.cmd == "make":
        if a.no_llm:
            cfg["llm"] = {"provider": "none"}
        accs = get_accounts(cfg)
        acc = accounts_mod.find(accs, a.account) if a.account else accs[0]
        if a.kind == "ngay":
            d = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
            script = scriptgen.build_day_script(d, a.label.upper(), salt=acc["name"])
        else:
            if not a.chi:
                ap.error("cần --chi")
            y, mth = (map(int, a.month.split("-")) if a.month else (dt.date.today().year, dt.date.today().month))
            script = scriptgen.build_month_script(chi_index(a.chi), y, mth, salt=acc["name"])
        script["key"] = f"{acc['name']}-{script['key']}"
        script, path, dur = build_and_render(cfg, script, ROOT / cfg.get("output_dir", "output") / "thu_cong", acc=acc)
        print("Video:", path)
        if a.queue:
            n = dt.datetime.now()
            get_store(cfg).add_video(script, path, dur, n, n + dt.timedelta(days=3), 4, account=acc["name"])
            print(f"Đã đưa vào hàng đợi của {acc['name']}.")
    elif a.cmd == "post":
        st = get_store(cfg)
        accs = get_accounts(cfg)
        if a.id:
            row = st.get(a.id)
            if not row:
                sys.exit("Không có video id này")
            post_row(cfg, st, row, accounts_mod.find(accs, a.account or row["account"]))
        elif a.file:
            from tuvi import tiktok
            acc = accounts_mod.find(accs, a.account) if a.account else accs[0]
            ok, msg = tiktok.upload(a.file, a.caption, a.tags.split(), acc["profile_dir"],
                                    headless=acc.get("headless", False), mode=acc.get("mode", "post"),
                                    ai_label=acc.get("ai_label", True), shots_dir=ROOT / "logs", proxy=acc["proxy_cfg"])
            print(ok, msg)
    elif a.cmd == "serve":
        serve(cfg, get_store(cfg))


if __name__ == "__main__":
    main()
