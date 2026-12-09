"""Tự cập nhật phần mềm từ GitHub và tự khởi động lại khi code thay đổi.

- Thư mục cài bằng git clone: dùng git fetch / git pull.
- Thư mục giải nén từ file zip: tải bản zip mới nhất từ GitHub rồi chép đè (giữ nguyên dữ liệu người dùng).
Không bao giờ đụng tới: accounts.yaml, data/, output/, logs/, chrome_profiles/, .venv/
"""
import datetime as dt
import io
import json
import logging
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import requests

from . import core

ROOT = core.ROOT
log = logging.getLogger("apptuvi.update")
PROTECT = {"accounts.yaml", "data", "output", "logs", "chrome_profiles", ".venv", ".git"}
STATE = ROOT / "data" / "update.json"


def settings():
    u = core.load_cfg().get("update", {}) or {}
    return {"auto": u.get("auto", True), "repo": u.get("repo", "alohabeauty36-bot/tuvi"),
            "branch": u.get("branch", "main"), "check_hours": float(u.get("check_hours", 6))}


def use_git():
    return (ROOT / ".git").exists() and shutil.which("git") is not None


def _git(*args, timeout=180):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=timeout)
    return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()


def head_sha():
    """Mã phiên bản code đang có trên ổ đĩa (đọc nhanh, không gọi mạng)."""
    if use_git():
        code, out, _ = _git("rev-parse", "HEAD", timeout=20)
        return out if code == 0 else None
    try:
        return json.loads((ROOT / "data" / "version.json").read_text(encoding="utf-8")).get("sha")
    except Exception:
        return None


def code_fingerprint():
    """Dấu vân tay của code trên ổ đĩa (đường dẫn + thời gian sửa + dung lượng file).
    Đổi khi code mới về bằng bất kỳ cách nào: git pull, GitHub Desktop, chép đè file zip..."""
    import hashlib
    h = hashlib.sha1()
    files = [ROOT / "requirements.txt", ROOT / "config.yaml", ROOT / "AppTuVi.bat"]
    for sub in ("tuvi",):
        for f in (ROOT / sub).rglob("*"):
            if f.is_file() and "__pycache__" not in f.parts and f.suffix in (".py", ".html", ".js", ".css"):
                files.append(f)
    for f in sorted(files):
        try:
            st = f.stat()
            h.update(f"{f.relative_to(ROOT).as_posix()}|{int(st.st_mtime)}|{st.st_size}\n".encode())
        except OSError:
            pass
    return h.hexdigest()[:12]


def current_version():
    if use_git():
        code, out, _ = _git("log", "-1", "--format=%H%n%h%n%cI%n%s", timeout=20)
        if code == 0:
            sha, short, date, subj = (out.split("\n") + ["", "", "", ""])[:4]
            return {"sha": sha, "short": short, "date": date, "subject": subj, "method": "git"}
    try:
        v = json.loads((ROOT / "data" / "version.json").read_text(encoding="utf-8"))
        return {**v, "method": "zip"}
    except Exception:
        return {"sha": None, "short": "không rõ", "date": "", "subject": "", "method": "zip"}


def _save_state(d):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")


def load_state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def check():
    """Kiểm tra có bản mới không. Trả về {behind, commits[], latest, checked_at, error}."""
    s = settings()
    res = {"checked_at": dt.datetime.now().isoformat(timespec="seconds"), "behind": 0, "commits": [],
           "latest": None, "error": None}
    try:
        if use_git():
            code, _, err = _git("fetch", "--quiet", "origin", s["branch"])
            if code != 0:
                raise RuntimeError(err or "git fetch lỗi")
            ref = f"origin/{s['branch']}"
            _, n, _ = _git("rev-list", "--count", f"HEAD..{ref}")
            res["behind"] = int(n or 0)
            _, latest, _ = _git("rev-parse", ref)
            res["latest"] = latest
            if res["behind"]:
                _, log_out, _ = _git("log", "--format=%h|%cI|%s", "-n", "20", f"HEAD..{ref}")
                res["commits"] = [dict(zip(("short", "date", "subject"), ln.split("|", 2)))
                                  for ln in log_out.splitlines() if ln]
        else:
            r = requests.get(f"https://api.github.com/repos/{s['repo']}/commits",
                             params={"sha": s["branch"], "per_page": 20}, timeout=20,
                             headers={"Accept": "application/vnd.github+json"})
            r.raise_for_status()
            items = r.json()
            cur = head_sha()
            res["latest"] = items[0]["sha"] if items else None
            for it in items:
                if it["sha"] == cur:
                    break
                res["commits"].append({"short": it["sha"][:7], "date": it["commit"]["committer"]["date"],
                                       "subject": it["commit"]["message"].split("\n")[0]})
            res["behind"] = len(res["commits"])
    except Exception as e:
        res["error"] = str(e)[:300]
        log.warning("Không kiểm tra được bản cập nhật: %s", res["error"])
    _save_state(res)
    return res


def _requirements_hash():
    try:
        return (ROOT / "requirements.txt").read_bytes()
    except Exception:
        return b""


def apply():
    """Tải bản mới về. Trả về {"updated": bool, "version": ..., "deps_changed": bool}."""
    s = settings()
    core.migrate_user_config()
    before_req = _requirements_hash()
    before = head_sha()
    if use_git():
        code, out, _ = _git("status", "--porcelain", "--untracked-files=no")
        if out:
            log.info("Cất tạm các thay đổi bạn tự sửa trong code (git stash) trước khi cập nhật.")
            _git("stash", "push", "-m", f"apptuvi-auto-update {dt.datetime.now():%Y-%m-%d %H:%M}")
        code, _, err = _git("pull", "--ff-only", "origin", s["branch"], timeout=600)
        if code != 0:
            log.warning("git pull không chạy được (%s), lấy đúng bản trên GitHub.", err[:200])
            code, _, err = _git("fetch", "origin", s["branch"], timeout=600)
            if code != 0:
                raise RuntimeError(f"Không tải được bản mới: {err[:300]}")
            code, _, err = _git("reset", "--hard", f"origin/{s['branch']}")
            if code != 0:
                raise RuntimeError(f"Không cập nhật được: {err[:300]}")
    else:
        url = f"https://codeload.github.com/{s['repo']}/zip/refs/heads/{s['branch']}"
        r = requests.get(url, timeout=300)
        r.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            prefix = z.namelist()[0].split("/")[0] + "/"
            for name in z.namelist():
                rel = name[len(prefix):]
                if not rel or rel.split("/")[0] in PROTECT:
                    continue
                dest = ROOT / rel
                if name.endswith("/"):
                    dest.mkdir(parents=True, exist_ok=True)
                    continue
                dest.parent.mkdir(parents=True, exist_ok=True)
                with z.open(name) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)
        latest = check().get("latest")
        (ROOT / "data").mkdir(exist_ok=True)
        (ROOT / "data" / "version.json").write_text(json.dumps({
            "sha": latest, "short": (latest or "")[:7], "date": dt.datetime.now().isoformat(timespec="seconds"),
            "subject": "Cập nhật từ GitHub"}, ensure_ascii=False), encoding="utf-8")
    after = head_sha()
    res = {"updated": before != after, "version": current_version(),
           "deps_changed": before_req != _requirements_hash()}
    _save_state({**load_state(), "behind": 0, "commits": [], "applied_at": dt.datetime.now().isoformat(timespec="seconds")})
    log.info("Đã cập nhật phần mềm lên bản %s.", res["version"].get("short"))
    return res


def restart():
    """Khởi động lại phần mềm để chạy code mới (cài thêm thư viện nếu cần)."""
    log.info("Đang khởi động lại phần mềm để chạy bản mới...")
    if os.name == "nt":
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen(["cmd", "/c", str(ROOT / "AppTuVi.bat"), "restart"], cwd=str(ROOT), creationflags=flags,
                         close_fds=True)
    else:
        subprocess.Popen([sys.executable, "-m", "tuvi.web", "--restart", "--no-browser"], cwd=str(ROOT),
                         start_new_session=True)
    import threading
    threading.Timer(1.0, lambda: os._exit(0)).start()
