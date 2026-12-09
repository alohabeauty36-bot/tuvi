"""AppTuVi – tự tìm chủ đề tử vi, làm video có giọng đọc VieNeu-TTS và đăng TikTok theo giờ vàng.

Các lệnh:
  python run.py check                     kiểm tra cài đặt
  python run.py accounts                  xem danh sách tài khoản (accounts.yaml)
  python run.py login [--account kenh1 | --missing]   đăng nhập TikTok cho từng tài khoản
  python run.py proxy-test                kiểm tra proxy của từng tài khoản
  python run.py voices                    xem danh sách giọng VieNeu-TTS
  python run.py trends                    xem chủ đề tử vi đang hot
  python run.py ai-trends [--force]       Agent Claude tìm trend trên web (tốn ~1–3 xu Mỹ, có cache)
  python run.py ai-usage                  xem chi phí Claude tháng này
  python run.py make ngay [--date 2026-12-09] [--label "HÔM NAY"]
  python run.py make thang --chi Ngo --month 2027-01
  python run.py produce                   làm cả lô video của hôm nay (theo config)
  python run.py post --id 3 | --file video.mp4 --caption "..."
  python run.py list                      xem hàng đợi
  python run.py serve                     chạy tự động: làm video + đăng theo giờ vàng
"""
import argparse
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tuvi import accounts as accounts_mod, scriptgen, trends  # noqa: E402
from tuvi.core import (build_and_render, do_login, get_accounts, get_store, get_tts, is_logged_in, load_cfg,  # noqa: E402
                       post_row, produce, proxy_test, serve, setup_logging)
from tuvi.knowledge import CHI, chi_index  # noqa: E402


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
    at = sub.add_parser("ai-trends")
    at.add_argument("--force", action="store_true", help="bỏ qua kết quả đã lưu, tìm lại")
    sub.add_parser("ai-usage")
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
                  f"{'đã đăng nhập' if is_logged_in(x) else 'CHƯA đăng nhập':<15} "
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
    elif a.cmd == "ai-trends":
        from tuvi import agent
        r = agent.find_trends(cfg, force=a.force)
        b = r["brief"]
        print(f"Claude {r['model']} lúc {r['at']} ({r['searches']} lượt tìm web, ~{r['vnd']} đ)")
        print("Tóm tắt:", b["summary"])
        print("Con giáp hot:", ", ".join(b["hot_chi"]))
        for t in b["topics"]:
            print(f"  - {t['title']}: {t['why']} -> {t['angle']}")
        print("Câu mở đầu:", " | ".join(b["hooks"]))
        print("Hashtag:", " ".join(b["hashtags"]))
    elif a.cmd == "ai-usage":
        from tuvi import agent
        u = agent.usage_summary()
        print(f"Tháng {u['month']}: {u['calls']} lần gọi Claude ({u['scripts']} kịch bản, {u['trends']} lần tìm trend, "
              f"{u['searches']} lượt tìm web), ~{u['usd']} USD ≈ {u['vnd']:,} đ".replace(",", "."))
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
            cfg["agent"] = {"enabled": False}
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
