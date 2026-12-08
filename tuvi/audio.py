"""Âm thanh: giọng đọc VieNeu-TTS, nhạc nền ngũ cung tự tổng hợp (không bản quyền), trộn âm."""
import logging
import math
import re
import wave

import numpy as np

log = logging.getLogger(__name__)
SR = 48000


# ------------------------------------------------------------------ chuẩn hóa lời đọc
def prepare_voice(text: str) -> str:
    t = text
    t = re.sub(r"(?:ngày\s+)?\b(\d{1,2})/(\d{1,2})/(\d{4})\b", r"ngày \1 tháng \2 năm \3", t, flags=re.I)
    t = re.sub(r"(?:tháng\s+)?\b(\d{1,2})/(\d{4})\b", r"tháng \1 năm \2", t, flags=re.I)
    t = re.sub(r"(?:ngày\s+)?\b(\d{1,2})/(\d{1,2})\b", r"ngày \1 tháng \2", t, flags=re.I)
    t = re.sub(r"(\d+)h\s*[–-]\s*(\d+)h", r"\1 giờ đến \2 giờ", t)
    t = t.replace("–", ", ").replace("·", ", ").replace("•", ", ").replace("&", " và ").replace("“", "").replace("”", "").replace("\n", ". ")
    t = re.sub(r"[\U0001F000-\U0001FFFF☀-➿#*]", "", t)
    return re.sub(r"\s+", " ", t).strip()


# ------------------------------------------------------------------ TTS
class TTS:
    def __init__(self, cfg: dict):
        self.engine = cfg.get("engine", "vieneu")
        self.voice = cfg.get("voice") or None
        self.tts = None
        if self.engine == "vieneu":
            from vieneu import Vieneu  # pip install vieneu
            self.tts = Vieneu(mode=cfg.get("mode", "v3turbo"))
            ref = cfg.get("ref_audio")
            if ref:
                self.tts.add_voice("giong_rieng", ref)
                self.voice = "giong_rieng"
            self.sr = int(getattr(self.tts, "sample_rate", 48000))
        elif self.engine == "silent":  # để chạy thử khi chưa cài VieNeu
            self.sr = SR
        else:
            raise ValueError(f"tts.engine không hỗ trợ: {self.engine}")

    def voices(self):
        return self.tts.list_preset_voices() if self.tts else []

    def _voice_id(self, voice):
        """voice có thể là tên giọng có sẵn hoặc đường dẫn file ghi âm để nhân bản giọng."""
        if not voice:
            return self.voice
        if str(voice).lower().endswith((".wav", ".mp3", ".flac", ".m4a")):
            if not hasattr(self, "_cloned"):
                self._cloned = {}
            if voice not in self._cloned:
                vid = f"giong_{len(self._cloned) + 1}"
                self.tts.add_voice(vid, voice)
                self._cloned[voice] = vid
            return self._cloned[voice]
        return voice

    def synth(self, text: str, voice=None) -> np.ndarray:
        """Trả về mono float32 ở 48 kHz."""
        text = prepare_voice(text)
        if self.engine == "silent":
            return np.zeros(int(SR * max(1.5, len(text) / 15)), np.float32)
        vid = self._voice_id(voice)
        kw = {"voice": vid} if vid else {}
        wav = np.asarray(self.tts.infer(text, **kw), np.float32).reshape(-1)
        return resample(wav, self.sr, SR)


def resample(x, sr_in, sr_out):
    if sr_in == sr_out or len(x) == 0:
        return x.astype(np.float32)
    try:
        import soxr
        return soxr.resample(x, sr_in, sr_out).astype(np.float32)
    except Exception:
        n = int(len(x) * sr_out / sr_in)
        return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


# ------------------------------------------------------------------ nhạc nền
def make_music(duration, cues=(), seed=3):
    N = int(SR * duration)
    t = np.arange(N) / SR
    L = np.zeros(N)
    R = np.zeros(N)
    rng = np.random.default_rng(seed)

    def hz(m):
        return 440 * 2 ** ((m - 69) / 12)

    def add(sig, start, pan=0.0, gain=1.0):
        i = int(start * SR)
        if i >= N:
            return
        j = min(N, i + len(sig))
        s = sig[: j - i] * gain
        L[i:j] += s * (1 - pan) * 0.85
        R[i:j] += s * (1 + pan) * 0.85

    progs = [[[57, 60, 64, 69], [53, 57, 60, 65], [48, 55, 60, 64], [55, 59, 62, 67]],
             [[50, 57, 62, 65], [55, 58, 62, 67], [53, 57, 60, 65], [57, 61, 64, 69]],
             [[52, 55, 59, 64], [48, 52, 55, 60], [55, 59, 62, 67], [50, 54, 57, 62]]]
    chords = progs[seed % len(progs)]
    seg = 8.0
    k = 0
    while k * seg < duration:
        notes = chords[k % 4]
        n = int(SR * (seg + 3))
        tt = np.arange(n) / SR
        env = np.minimum(1, tt / 2.5) * np.clip((seg + 3 - tt) / 3.0, 0, 1)
        sig = np.zeros(n)
        for m in notes:
            f = hz(m)
            for det in (-0.12, 0.0, 0.13):
                ff = f * 2 ** (det / 12)
                sig += np.sin(2 * np.pi * ff * tt + rng.random() * 6) + 0.25 * np.sin(4 * np.pi * ff * tt)
        sig *= env * (0.75 + 0.25 * np.sin(2 * np.pi * 0.15 * tt))
        add(sig / 40, k * seg)
        add(np.sin(2 * np.pi * hz(notes[0] - 12) * tt) * env / 14, k * seg)
        k += 1

    def bell(m, length=3.5):
        n = int(SR * length)
        tt = np.arange(n) / SR
        f = hz(m)
        s = (np.sin(2 * np.pi * f * tt) * np.exp(-tt * 1.6)
             + 0.35 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 3.5)
             + 0.15 * np.sin(2 * np.pi * f * 5.4 * tt) * np.exp(-tt * 6))
        return s * np.minimum(1, tt / 0.004)

    penta = [69, 72, 74, 76, 79, 81, 84]
    x = 1.5
    while x < duration - 4:
        add(bell(int(rng.choice(penta))), x, pan=float(rng.uniform(-0.6, 0.6)), gain=0.07)
        x += float(rng.choice([1.0, 1.5, 2.0, 2.5]))
    for c in cues:
        add(bell(81, 4.0), c, gain=0.14)
        add(bell(88, 4.0), c + 0.12, gain=0.14)
    for d, g in [(0.31, 0.35), (0.47, 0.25), (0.73, 0.18)]:
        s = int(d * SR)
        L2, R2 = L.copy(), R.copy()
        L[s:] += R2[:-s] * g
        R[s:] += L2[:-s] * g
    fade = np.minimum(1, t / 2.0) * np.clip((duration - t) / 3.0, 0, 1)
    out = np.stack([L * fade, R * fade], 1)
    return (out / (np.abs(out).max() + 1e-9) * 0.5).astype(np.float32)


# ------------------------------------------------------------------ hiệu ứng âm thanh (tự tổng hợp)
def sfx_ting():
    n = int(SR * 1.6)
    t = np.arange(n) / SR
    s = np.zeros(n)
    for f, a, dec in [(1568, 1.0, 3.0), (2349, 0.5, 4.0), (3136, 0.25, 6.0), (4186, 0.12, 8.0)]:
        s += a * np.sin(2 * np.pi * f * t) * np.exp(-t * dec)
    s *= np.minimum(1, t / 0.002)
    return (s / np.abs(s).max()).astype(np.float32)


def sfx_whoosh(seed=1):
    n = int(SR * 0.45)
    t = np.arange(n) / SR
    noise = np.random.default_rng(seed).standard_normal(n)
    # lọc thông thấp đơn giản, tần số cắt quét lên rồi xuống
    out = np.zeros(n)
    y = 0.0
    for i in range(n):
        fc = 300 + 3500 * math.sin(math.pi * t[i] / t[-1])
        a = 1 - math.exp(-2 * math.pi * fc / SR)
        y += a * (noise[i] - y)
        out[i] = y
    env = np.sin(np.pi * t / t[-1]) ** 2
    s = out * env
    return (s / (np.abs(s).max() + 1e-9)).astype(np.float32)


def sfx_drum():
    n = int(SR * 0.9)
    t = np.arange(n) / SR
    f = 55 + 90 * np.exp(-t * 18)
    ph = 2 * np.pi * np.cumsum(f) / SR
    body = np.sin(ph) * np.exp(-t * 5.5)
    click = np.random.default_rng(2).standard_normal(n) * np.exp(-t * 90) * 0.25
    s = body + click
    return (s / np.abs(s).max()).astype(np.float32)


def add_sfx(stereo, events, gain=0.5):
    """events: [(thời điểm giây, 'ting'|'whoosh'|'drum')]"""
    bank = {"ting": (sfx_ting(), 0.45), "whoosh": (sfx_whoosh(), 0.35), "drum": (sfx_drum(), 0.9)}
    out = stereo.copy()
    for t, kind in events:
        s, g = bank[kind]
        i = int(t * SR)
        if i >= len(out):
            continue
        j = min(len(out), i + len(s))
        out[i:j] += (s[: j - i] * g * gain)[:, None]
    return np.clip(out, -0.98, 0.98)


# ------------------------------------------------------------------ trộn
def mix(voice_mono, music_st, music_gain=0.35):
    n = max(len(voice_mono), len(music_st))
    v = np.zeros(n, np.float32)
    v[: len(voice_mono)] = voice_mono
    m = np.zeros((n, 2), np.float32)
    m[: len(music_st)] = music_st
    peak = np.abs(v).max()
    if peak > 0:
        v = v / peak * 0.85
    # ducking: nhạc nhỏ lại khi có giọng
    win = int(0.25 * SR)
    c = np.concatenate([[0.0], np.cumsum(np.abs(v), dtype=np.float64)])
    idx = np.arange(n)
    lo = np.clip(idx - win // 2, 0, n)
    hi = np.clip(idx + win // 2, 0, n)
    env = ((c[hi] - c[lo]) / win).astype(np.float32)
    duck = 1 - 0.55 * np.clip(env / 0.04, 0, 1)
    out = m * (music_gain * duck)[:, None] + v[:, None]
    return np.clip(out, -0.98, 0.98)


def write_wav(path, stereo):
    data = (stereo * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
