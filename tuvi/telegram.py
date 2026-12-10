"""Gửi tin nhắn qua bot Telegram (Bot API, chỉ cần requests)."""
import logging

import requests

log = logging.getLogger(__name__)

API = "https://api.telegram.org/bot{token}/{method}"
LIMIT = 4000  # Telegram nhận tối đa 4096 ký tự mỗi tin
POLLING = False   # True khi PhoneWatcher đang đọc tin (getUpdates) -> find_chats dùng danh sách đã nhớ
_RECENT = {}      # chat_id -> {id, name, type} của các tin vừa nhận


class TelegramError(Exception):
    pass


def _call(token, method, _timeout=20, **params):
    token = str(token or "").strip()
    if not token:
        raise TelegramError("Chưa có mã bot Telegram (token). Lấy mã từ @BotFather rồi dán vào Cài đặt.")
    try:
        r = requests.post(API.format(token=token, method=method), json=params, timeout=_timeout)
    except requests.RequestException as e:
        msg = str(e).replace(token, "***")  # không để lộ mã bot trong log
        raise TelegramError("Không kết nối được Telegram. Kiểm tra mạng (một số mạng chặn Telegram) rồi thử lại. "
                            f"Chi tiết: {msg[:120]}")
    try:
        d = r.json()
    except ValueError:
        d = {}
    if not d.get("ok"):
        desc = str(d.get("description") or r.text[:150])
        if r.status_code == 401 or "Unauthorized" in desc:
            raise TelegramError("Mã bot (token) không đúng. Kiểm tra lại mã @BotFather đưa.")
        if "chat not found" in desc.lower():
            raise TelegramError("Không tìm thấy cuộc trò chuyện. Hãy nhắn một tin bất kỳ cho bot trước, rồi bấm “Tìm chat ID”.")
        if "blocked" in desc.lower():
            raise TelegramError("Bạn đã chặn bot. Mở Telegram, bỏ chặn bot rồi thử lại.")
        raise TelegramError(f"Telegram báo lỗi: {desc}")
    return d.get("result")


def _chunks(text):
    """Chia tin dài thành nhiều tin, cắt ở chỗ xuống dòng."""
    out, cur = [], ""
    for line in text.split("\n"):
        if len(cur) + len(line) + 1 > LIMIT and cur:
            out.append(cur)
            cur = ""
        cur += (("\n" if cur else "") + line)[:LIMIT]
    if cur:
        out.append(cur)
    return out


def send(token, chat_id, text, html=True):
    if not str(chat_id or "").strip():
        raise TelegramError("Chưa có chat ID. Nhắn một tin cho bot rồi bấm “Tìm chat ID” trong Cài đặt.")
    for part in _chunks(text):
        params = {"chat_id": str(chat_id).strip(), "text": part, "disable_web_page_preview": True}
        if html:
            params["parse_mode"] = "HTML"
        _call(token, "sendMessage", **params)
    return True


def bot_name(token):
    me = _call(token, "getMe") or {}
    return "@" + me.get("username", "") if me.get("username") else me.get("first_name", "")


def _chat_of(u):
    msg = u.get("message") or u.get("channel_post") or u.get("my_chat_member") or {}
    c = msg.get("chat") or {}
    if c.get("id") is None:
        return None
    if (msg.get("from") or {}).get("is_bot") and c.get("type") == "private":
        return None  # tin của bot khác (điện thoại) không phải chat của người dùng
    name = c.get("title") or " ".join(x for x in (c.get("first_name"), c.get("last_name")) if x) or c.get("username") or ""
    return {"id": str(c["id"]), "name": name, "type": c.get("type", "")}


def remember_chat(u):
    c = _chat_of(u)
    if c:
        _RECENT.pop(c["id"], None)
        _RECENT[c["id"]] = c


def find_chats(token):
    """Các cuộc trò chuyện vừa nhắn cho bot (để người dùng khỏi phải tự tìm chat ID)."""
    if POLLING:  # đang có luồng đọc tin cho điện thoại: dùng các chat nó đã thấy (gọi getUpdates lúc này sẽ xung đột)
        return list(reversed(list(_RECENT.values())))
    seen, out = set(), []
    for u in reversed(_call(token, "getUpdates", limit=50) or []):
        c = _chat_of(u)
        if not c or c["id"] in seen:
            continue
        seen.add(c["id"])
        out.append(c)
    return out
