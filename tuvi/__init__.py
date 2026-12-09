"""AppTuVi - phần mềm tự động làm và đăng video tử vi."""
import os
import sys

# Khi chạy nền bằng pythonw (không có cửa sổ lệnh) trên Windows:
# - sys.stdout/sys.stderr là None -> chuyển vào file để thư viện không bị lỗi khi in
# - các tiến trình con (ffmpeg, trình điều khiển Chrome) không được bật cửa sổ đen
if os.name == "nt" and sys.stdout is None:
    _log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
    os.makedirs(_log_dir, exist_ok=True)
    _f = open(os.path.join(_log_dir, "console.log"), "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stdout or _f
    sys.stderr = sys.stderr or _f

    import subprocess as _sp

    _orig_init = _sp.Popen.__init__

    def _no_window_init(self, *args, **kwargs):
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | 0x08000000  # CREATE_NO_WINDOW
        _orig_init(self, *args, **kwargs)

    _sp.Popen.__init__ = _no_window_init
