"""Đăng video lên TikTok qua TikTok Studio (web), dùng một Chrome profile riêng đã đăng nhập sẵn.

- Phần mềm KHÔNG lưu mật khẩu. Bạn đăng nhập 1 lần bằng lệnh `python run.py login`,
  phiên đăng nhập được giữ trong thư mục profile.
- Giao diện TikTok thay đổi thường xuyên: các bộ chọn (selector) gom ở SEL/TEXTS bên dưới để dễ sửa.
"""
import logging
import random
import time
from pathlib import Path

log = logging.getLogger(__name__)

UPLOAD_URL = "https://www.tiktok.com/tiktokstudio/upload?from=webapp"
LOGIN_URL = "https://www.tiktok.com/login"
STUDIO_URL = "https://www.tiktok.com/tiktokstudio/content"

SEL = {
    "file_input": 'input[type="file"]',
    "caption": 'div[contenteditable="true"]',
    "post_btn": 'button[data-e2e="post_video_button"]',
    "switch": "[role='switch'], input[type='checkbox']",
    "modal": ".TUXModal-overlay, [role='dialog'][aria-modal='true']",
    "modal_scope": "[data-floating-ui-portal], [role='dialog']",
}
TEXTS = {
    "uploaded": ["Đã tải lên", "Uploaded"],
    "post_now": ["Đăng ngay", "Post now"],
    "success": ["Video của bạn đã được đăng", "Your video has been uploaded", "Quản lý bài đăng", "Manage posts"],
    "show_more": ["Hiển thị thêm", "Show more", "Cài đặt nâng cao", "Advanced settings"],
    "ai_label": ["Nội dung do AI tạo", "AI-generated content"],
    "ai_confirm": ["Bật", "Turn on"],
    "draft": ["Lưu bản nháp", "Save draft"],
    "login_markers": ["Đăng nhập vào TikTok", "Log in to TikTok"],
    # Nút để đóng các hộp thoại TikTok hay bật lên (kiểm tra nội dung tự động, thông báo tính năng mới...).
    # Không có "Hủy" để tránh lỡ tay hủy video; nếu không khớp nút nào thì nhấn Esc.
    "modal_buttons": ["Bật", "Turn on", "Đã hiểu", "Got it", "OK", "Tiếp tục", "Continue", "Để sau", "Not now",
                      "Đóng", "Close"],
}


class NotLoggedIn(Exception):
    pass


def _sleep(a=0.6, b=1.6):
    time.sleep(random.uniform(a, b))


def _open(profile_dir, headless=False, proxy=None, hidden=False):
    """hidden=True: Chrome vẫn chạy có giao diện (đỡ bị nghi là bot) nhưng cửa sổ nằm ngoài màn hình."""
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    Path(profile_dir).mkdir(parents=True, exist_ok=True)
    args = ["--window-position=-32000,-32000", "--window-size=1280,900"] if hidden else ["--start-maximized"]
    kw = dict(user_data_dir=str(Path(profile_dir).resolve()), headless=headless, no_viewport=True,
              locale="vi-VN", args=args)
    if proxy:
        kw["proxy"] = proxy
    try:
        ctx = pw.chromium.launch_persistent_context(channel="chrome", **kw)  # dùng Chrome đã cài trên máy
    except Exception as e:
        log.warning("Không mở được Chrome (%s), thử Chromium của Playwright...", e)
        ctx = pw.chromium.launch_persistent_context(**kw)
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.set_default_timeout(30000)
    return pw, ctx, page


def _close(pw, ctx):
    try:
        ctx.close()
    finally:
        pw.stop()


def _visible_text(page, texts, timeout=0):
    for t in texts:
        loc = page.get_by_text(t, exact=False).first
        try:
            if timeout:
                loc.wait_for(state="visible", timeout=timeout)
                return loc
            if loc.count() and loc.is_visible():
                return loc
        except Exception:
            pass
    return None


def _click_button_text(page, texts):
    for t in texts:
        loc = page.get_by_role("button", name=t).first
        try:
            if loc.count() and loc.is_visible() and loc.is_enabled():
                loc.click()
                return True
        except Exception:
            pass
    return False


def _has_session(ctx):
    try:
        return any(c["name"] == "sessionid" and c.get("value") for c in ctx.cookies("https://www.tiktok.com"))
    except Exception:
        return False


# ------------------------------------------------------------------ thông tin kênh của chính tài khoản
PASSPORT_URL = "https://www.tiktok.com/passport/web/account/info/?aid=1459&app_name=tiktok_web&device_platform=web_pc"


def _rehydration(page):
    """Dữ liệu TikTok nhúng sẵn trong trang (thẻ __UNIVERSAL_DATA_FOR_REHYDRATION__)."""
    try:
        raw = page.evaluate("() => { const e = document.getElementById('__UNIVERSAL_DATA_FOR_REHYDRATION__');"
                            " return e ? e.textContent : null; }")
        if raw:
            import json
            return (json.loads(raw) or {}).get("__DEFAULT_SCOPE__", {}) or {}
    except Exception:
        pass
    return {}


def _num(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _count(text):
    """Đổi chữ số TikTok hiện ("1234", "12.3K", "1,2M", "4,5 N", "1,2 Tr") thành số nguyên."""
    t = str(text or "").strip().upper().replace(" ", "")
    if not t:
        return None
    mult = 1
    for suf, m in (("TR", 10**6), ("M", 10**6), ("B", 10**9), ("K", 1000), ("N", 1000)):
        if t.endswith(suf):
            t, mult = t[: -len(suf)], m
            break
    if mult == 1:
        t = t.replace(".", "").replace(",", "")
    else:
        t = t.replace(",", ".")
    try:
        return int(round(float(t) * mult))
    except ValueError:
        return None


def read_profile(ctx, page, name=""):
    """Đọc thông tin kênh TikTok đang đăng nhập trong Chrome này: @id, tên hiển thị, ảnh đại diện,
    follower, lượt thích, số video. Trả về dict, hoặc None nếu chưa đăng nhập."""
    info = {}
    # 1) Tài khoản nào đang đăng nhập (dùng phiên đăng nhập sẵn có, không cần mở trang)
    try:
        r = ctx.request.get(PASSPORT_URL, timeout=20000)
        d = (r.json() or {}).get("data") or {}
        if d.get("username"):
            info.update(unique_id=d["username"], nickname=d.get("screen_name") or "",
                        avatar=d.get("avatar_url") or "", user_id=str(d.get("user_id_str") or d.get("user_id") or ""))
    except Exception as e:
        log.debug("[%s] passport: %s", name, e)
    # 2) Nếu chưa ra: đọc từ trang chủ TikTok
    if not info.get("unique_id"):
        try:
            page.goto("https://www.tiktok.com/", wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(2500)
            u = (_rehydration(page).get("webapp.app-context") or {}).get("user") or {}
            if u.get("uniqueId"):
                info.update(unique_id=u["uniqueId"], nickname=u.get("nickName") or u.get("nickname") or "",
                            avatar=(u.get("avatarUri") or [""])[0] if isinstance(u.get("avatarUri"), list)
                            else u.get("avatarUri") or "", user_id=str(u.get("uid") or ""))
        except Exception as e:
            log.debug("[%s] trang chủ: %s", name, e)
    if not info.get("unique_id"):
        return None
    # 3) Trang cá nhân: tên, ảnh lớn, tiểu sử, số liệu
    try:
        page.goto(f"https://www.tiktok.com/@{info['unique_id']}", wait_until="domcontentloaded", timeout=45000)
        page.wait_for_timeout(2500)
        ui = (_rehydration(page).get("webapp.user-detail") or {}).get("userInfo") or {}
        u, st = ui.get("user") or {}, ui.get("stats") or ui.get("statsV2") or {}
        if u:
            info["nickname"] = u.get("nickname") or info.get("nickname", "")
            info["avatar"] = u.get("avatarLarger") or u.get("avatarMedium") or info.get("avatar", "")
            info["bio"] = u.get("signature") or ""
            info["verified"] = bool(u.get("verified"))
        if st:
            info.update(followers=_num(st.get("followerCount")), following=_num(st.get("followingCount")),
                        likes=_num(st.get("heartCount") or st.get("heart")), videos=_num(st.get("videoCount")))
    except Exception as e:
        log.debug("[%s] trang cá nhân: %s", name, e)
    # Lượt xem các video đang hiện trên trang cá nhân (TikTok không cho biết tổng lượt xem của kênh)
    try:
        page.wait_for_selector('[data-e2e="video-views"]', timeout=8000)
        texts = page.eval_on_selector_all('[data-e2e="video-views"]', "els => els.map(e => e.textContent)")
        views = [v for v in (_count(t) for t in texts) if v is not None]
        if views:
            info["views"] = sum(views)
            info["views_videos"] = len(views)
    except Exception as e:
        log.debug("[%s] lượt xem: %s", name, e)
    # 4) Tải ảnh đại diện (dùng chung phiên, proxy của tài khoản)
    if info.get("avatar"):
        try:
            r = ctx.request.get(info["avatar"], timeout=20000)
            if r.ok:
                info["avatar_bytes"] = r.body()
        except Exception as e:
            log.debug("[%s] ảnh đại diện: %s", name, e)
    return info


def fetch_profile(profile_dir, proxy=None, name=""):
    """Mở Chrome của tài khoản (cửa sổ ẩn ngoài màn hình), đọc thông tin kênh rồi đóng lại."""
    pw, ctx, page = _open(profile_dir, headless=False, proxy=proxy, hidden=True)
    try:
        if not _has_session(ctx):
            return None
        return read_profile(ctx, page, name)
    finally:
        try:
            _close(pw, ctx)
        except Exception:
            pass


def _grab_info(ctx, page, name, info_out):
    if info_out is None or not ctx.pages:
        return
    try:
        log.info("[%s] Đang lấy thông tin kênh TikTok...", name)
        info = read_profile(ctx, ctx.pages[-1], name)
        if info:
            info_out.update(info)
    except Exception as e:
        log.warning("[%s] Không lấy được thông tin kênh: %s", name, short_err(e))


def login_wait(profile_dir, proxy=None, name="", cancel=None, timeout_s=900, info_out=None):
    """Mở Chrome tới trang đăng nhập TikTok, tự nhận ra khi đã đăng nhập xong rồi đóng lại."""
    pw, ctx, page = _open(profile_dir, headless=False, proxy=proxy)
    try:
        if _has_session(ctx):
            page.goto(UPLOAD_URL, wait_until="domcontentloaded")
            _sleep(2, 3)
            if "login" not in page.url:
                log.info("[%s] Tài khoản đã đăng nhập sẵn.", name)
                _grab_info(ctx, page, name, info_out)
                return True
        page.goto(LOGIN_URL, wait_until="domcontentloaded")
        log.info("[%s] Đang chờ bạn đăng nhập TikTok trên cửa sổ Chrome vừa mở...", name)
        t0 = time.time()
        while time.time() - t0 < timeout_s:
            if cancel is not None and cancel.is_set():
                log.info("[%s] Đã hủy đăng nhập.", name)
                return False
            if not ctx.pages:
                log.info("[%s] Cửa sổ Chrome đã bị đóng trước khi đăng nhập xong.", name)
                return False
            if _has_session(ctx):
                log.info("[%s] Đăng nhập thành công, đang lưu phiên...", name)
                time.sleep(4)
                _grab_info(ctx, page, name, info_out)
                return True
            time.sleep(2)
        log.info("[%s] Hết thời gian chờ đăng nhập.", name)
        return False
    finally:
        try:
            _close(pw, ctx)
        except Exception:
            pass


def open_profile(profile_dir, proxy=None, name="", url=None, cancel=None, max_hours=8):
    """Mở Chrome của tài khoản cho người dùng tự thao tác. Chờ tới khi đóng hết cửa sổ (hoặc bấm Đóng trên
    trang quản trị). Trả về True/False = còn đăng nhập hay không, None nếu không xác định."""
    pw, ctx, page = _open(profile_dir, headless=False, proxy=proxy)
    logged = None
    try:
        try:
            page.goto(url or STUDIO_URL, wait_until="domcontentloaded", timeout=60000)
        except Exception as e:
            log.warning("[%s] Không mở được trang TikTok: %s", name, short_err(e))
        log.info("[%s] Đã mở Chrome của tài khoản. Đóng cửa sổ Chrome khi dùng xong.", name)
        t0 = time.time()
        while time.time() - t0 < max_hours * 3600:
            if cancel is not None and cancel.is_set():
                break
            try:
                pages = ctx.pages
            except Exception:
                break
            if not pages:
                break
            try:
                logged = _has_session(ctx)
                pages[-1].wait_for_timeout(1500)  # để Playwright cập nhật trạng thái cửa sổ
            except Exception:
                time.sleep(0.5)
        log.info("[%s] Đã đóng Chrome của tài khoản.", name)
        return logged
    finally:
        try:
            _close(pw, ctx)
        except Exception:
            pass


def is_logged_in(page):
    page.goto(UPLOAD_URL, wait_until="domcontentloaded")
    _sleep(3, 5)
    if "login" in page.url:
        return False
    try:
        page.locator(SEL["file_input"]).first.wait_for(state="attached", timeout=20000)
        return True
    except Exception:
        return False


def _dismiss_modals(page, rounds=4):
    """Đóng các hộp thoại TikTok đang che trang. Trả về số hộp thoại đã đóng."""
    closed = 0
    for _ in range(rounds):
        try:
            ov = page.locator(SEL["modal"])
            if not ov.count() or not ov.first.is_visible():
                return closed
        except Exception:
            return closed
        clicked = False
        scope = page.locator(SEL["modal_scope"])
        for t in TEXTS["modal_buttons"]:
            try:
                b = scope.get_by_role("button", name=t, exact=True)
                if b.count() and b.first.is_visible():
                    b.first.click(timeout=3000)
                    log.info("Đã đóng hộp thoại của TikTok (bấm '%s')", t)
                    clicked = True
                    break
            except Exception:
                pass
        if not clicked:
            page.keyboard.press("Escape")
            log.info("Đã đóng hộp thoại của TikTok (phím Esc)")
        closed += 1
        _sleep(0.8, 1.4)
    return closed


def _safe_click(page, locator, what, tries=4):
    """Bấm vào phần tử; nếu bị hộp thoại che thì đóng hộp thoại rồi bấm lại."""
    last = None
    for _ in range(tries):
        _dismiss_modals(page)
        try:
            locator.click(timeout=8000)
            return
        except Exception as e:
            last = e
            _sleep(1, 2)
    raise RuntimeError(f"Không bấm được {what}: {short_err(last)}")


def short_err(e):
    return str(e).split("\nCall log")[0].strip()[:300]


def _set_ai_label(page):
    for t in TEXTS["show_more"]:
        loc = page.get_by_text(t, exact=True).first
        try:
            if loc.count() and loc.is_visible():
                loc.click()
                _sleep()
                break
        except Exception:
            pass
    for t in TEXTS["ai_label"]:
        label = page.get_by_text(t, exact=False).first
        try:
            if not label.count():
                continue
            label.scroll_into_view_if_needed()
            box = label.locator(f"xpath=ancestor::div[.//*[@role='switch'] or .//input[@type='checkbox']][1]")
            sw = box.locator(SEL["switch"]).first
            state = sw.get_attribute("aria-checked")
            if state is None:
                try:
                    state = "true" if sw.is_checked() else "false"
                except Exception:
                    state = "false"
            if state != "true":
                sw.click()
                _sleep()
                _click_button_text(page, TEXTS["ai_confirm"])
            log.info("Đã bật nhãn 'Nội dung do AI tạo'")
            return True
        except Exception as e:
            log.debug("AI label: %s", e)
    log.warning("Không tìm thấy công tắc 'Nội dung do AI tạo' (TikTok có thể đã đổi giao diện).")
    return False


def upload(video_path, caption, hashtags, profile_dir, headless=False, mode="post", ai_label=True,
           shots_dir="logs", wait_upload_s=600, proxy=None):
    """Đăng 1 video. mode='post' đăng luôn, mode='draft' lưu nháp. Trả về (ok, thông báo)."""
    video_path = str(Path(video_path).resolve())
    pw, ctx, page = _open(profile_dir, headless=headless, proxy=proxy)
    try:
        page.goto(UPLOAD_URL, wait_until="domcontentloaded")
        _sleep(3, 5)
        if "login" in page.url or _visible_text(page, TEXTS["login_markers"]):
            raise NotLoggedIn("Chưa đăng nhập TikTok. Chạy: python run.py login")

        page.locator(SEL["file_input"]).first.wait_for(state="attached", timeout=60000)
        page.locator(SEL["file_input"]).first.set_input_files(video_path)
        log.info("Đang tải video lên TikTok...")

        editor = page.locator(SEL["caption"]).first
        editor.wait_for(state="visible", timeout=120000)
        _sleep(2, 3)
        _safe_click(page, editor, "ô nhập nội dung")
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        page.keyboard.type(caption, delay=random.randint(25, 60))
        for tag in hashtags:
            page.keyboard.type(" " + tag, delay=random.randint(40, 80))
            _sleep(1.2, 2.0)
            page.keyboard.type(" ")
        _sleep()

        if ai_label:
            _dismiss_modals(page)
            _set_ai_label(page)

        btn = page.locator(SEL["post_btn"]).first
        t0 = time.time()
        while time.time() - t0 < wait_upload_s:
            _dismiss_modals(page, rounds=1)
            try:
                if btn.is_visible() and btn.is_enabled() and btn.get_attribute("aria-disabled") != "true" \
                        and btn.get_attribute("data-disabled") != "true":
                    if _visible_text(page, TEXTS["uploaded"]) or time.time() - t0 > 90:
                        break
            except Exception:
                pass
            time.sleep(2)
        else:
            raise TimeoutError("Hết thời gian chờ TikTok xử lý video")
        _sleep(2, 4)

        if mode == "draft":
            if not _click_button_text(page, TEXTS["draft"]):
                raise RuntimeError("Không thấy nút Lưu bản nháp")
        else:
            _safe_click(page, btn, "nút Đăng")
        log.info("Đã bấm %s, chờ xác nhận...", "Lưu nháp" if mode == "draft" else "Đăng")

        t0 = time.time()
        while time.time() - t0 < 180:
            if mode != "draft":
                _click_button_text(page, TEXTS["post_now"])
            if "/tiktokstudio/content" in page.url or _visible_text(page, TEXTS["success"]):
                return True, "Đăng thành công"
            time.sleep(2)
        raise TimeoutError("Không thấy xác nhận đăng thành công")
    except Exception as e:
        try:
            Path(shots_dir).mkdir(parents=True, exist_ok=True)
            shot = Path(shots_dir) / f"tiktok_loi_{int(time.time())}.png"
            page.screenshot(path=str(shot), full_page=True)
            log.error("Lỗi đăng TikTok: %s (ảnh chụp: %s)", short_err(e), shot)
        except Exception:
            log.error("Lỗi đăng TikTok: %s", short_err(e))
        log.debug("Chi tiết lỗi: %s", e)
        return False, short_err(e)
    finally:
        _close(pw, ctx)
