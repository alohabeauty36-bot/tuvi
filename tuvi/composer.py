"""Ghép mọi thứ: kịch bản -> giọng đọc -> hình -> video .mp4 hoàn chỉnh."""
import json
import logging
import math
import shutil
import subprocess
import time
from pathlib import Path

import numpy as np

from . import audio, render

log = logging.getLogger(__name__)

MIN_LEN = {"intro": 4.5, "cards": 6.5, "quote": 6.0, "aspect": 5.0, "ranking": 6.0, "hours": 6.0,
           "calendar": 7.0, "luck": 6.0, "outro": 6.5}
LEAD, TAIL = 0.4, 0.7


def make_video(script: dict, tts: audio.TTS, out_path: Path, vcfg: dict, channel="", voice=None):
    if vcfg.get("style", "thay") == "thay" and script.get("beats"):
        return make_video_thay(script, tts, out_path, vcfg, voice)
    return make_video_cosmic(script, tts, out_path, vcfg, channel, voice)


def _finish(work, files, wav, out_path, vcfg):
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{Path(f).name}'\n" for f in files), encoding="utf-8")
    ff = render.ffmpeg_exe()
    vonly = work / "video_only.mp4"
    subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    str(vonly)], check=True, cwd=str(work))
    tmp = out_path.with_name(out_path.stem + ".tmp.mp4")
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(vonly), "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(tmp)],
                   check=True)
    tmp.replace(out_path)
    if not vcfg.get("keep_work", False):
        shutil.rmtree(work, ignore_errors=True)


def _workdir(script, out_path):
    out_path = Path(out_path)
    work = out_path.parent / (out_path.stem + "_work")
    work.mkdir(parents=True, exist_ok=True)
    (work / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return work


def make_video_thay(script, tts, out_path, vcfg, voice=None):
    """Kiểu 'Thầy tử vi': nhân vật nhép miệng theo giọng + phụ đề theo từng câu."""
    from . import thay
    t0 = time.time()
    fps = int(vcfg.get("fps", 30))
    out_path = Path(out_path)
    work = _workdir(script, out_path)
    beats = script["beats"]
    lead, tail = 0.25, 0.35
    voices, starts, vlens = [], [], []
    t = 0.3
    for i, b in enumerate(beats):
        log.info("TTS đoạn %d/%d", i + 1, len(beats))
        v = tts.synth(b["text"], voice)
        voices.append(v)
        starts.append(t)
        vlens.append(len(v) / audio.SR)
        t += lead + len(v) / audio.SR + tail
    total = math.ceil((t + 0.6) * fps) / fps
    n = int(round(total * fps))
    track = np.zeros(int(total * audio.SR) + audio.SR, np.float32)
    for s, v in zip(starts, voices):
        i = int((s + lead) * audio.SR)
        track[i:i + len(v)] += v[: max(0, len(track) - i)]
    peak = np.abs(track).max()
    voice_norm = track / peak * 0.85 if peak > 0 else track
    pages, btl = thay.build_plan(beats, starts, vlens, lead, tail)
    music = audio.make_music(total + 0.5, cues=(), seed=abs(hash(script.get("key", ""))) % 3)
    mixed = audio.mix(track, music, float(vcfg.get("music_gain", 0.25)))
    if vcfg.get("sfx", True):
        events = []
        for i, b in enumerate(btl):
            if i > 0:
                events.append((max(0.0, b["t0"] - 0.05), "ting"))
            if b.get("overlay"):
                events.append((b["t0"] + 0.02, "whoosh"))
            if b.get("cta"):  # thẻ theo dõi bật lên + tiếng "ting" lúc nút chuyển "Đã theo dõi"
                events.append((b["t0"] + 0.02, "whoosh"))
                events.append((b["ss"] + 0.55 * max(0.5, b["t1"] - b["ss"]), "ting"))
            if b.get("sfx") == "drum":
                events.append((b["t0"] + (0.12 if b.get("overlay") else 0.18), "drum"))
        for p in pages:
            if p["t0"] > btl[p["beat"]]["t0"] + 0.01:
                events.append((p["t0"] - 0.05, "whoosh"))
        mixed = audio.add_sfx(mixed, events, float(vcfg.get("sfx_gain", 0.5)))
    wav = work / "audio.wav"
    audio.write_wav(wav, mixed[: int(total * audio.SR)])

    levels, smooth = thay.mouth_levels(voice_norm, audio.SR, fps, n)
    plan = {"head": script["head"], "beats": btl, "pages": pages, "levels": levels, "smooth": smooth,
            "blinks": thay.blink_frames(n, fps), "total": total, "fps": fps}
    log.info("Dựng video 'Thầy tử vi' %.1f giây...", total)
    files = thay.render_video(plan, work, workers=vcfg.get("workers"))
    _finish(work, files, wav, out_path, vcfg)
    log.info("Xong %s (%.1fs video, mất %.0fs)", out_path.name, total, time.time() - t0)
    return out_path, total


def make_video_cosmic(script: dict, tts: audio.TTS, out_path: Path, vcfg: dict, channel="", voice=None):
    t0 = time.time()
    fps = int(vcfg.get("fps", 30))
    out_path = Path(out_path)
    work = out_path.with_suffix("")
    work = work.parent / (work.name + "_work")
    work.mkdir(parents=True, exist_ok=True)
    (work / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    # 1) Giọng đọc từng cảnh
    voices, lengths = [], []
    for i, sc in enumerate(script["scenes"]):
        log.info("TTS cảnh %d/%d", i + 1, len(script["scenes"]))
        v = tts.synth(sc.get("voice", ""), voice) if sc.get("voice") else np.zeros(0, np.float32)
        voices.append(v)
        L = max(MIN_LEN.get(sc["type"], 5.0), len(v) / audio.SR + LEAD + TAIL)
        lengths.append(round(L * fps) / fps)
    total = sum(lengths)
    starts = [sum(lengths[:k]) for k in range(len(lengths))]

    # 2) Âm thanh
    track = np.zeros(int(total * audio.SR) + audio.SR, np.float32)
    for s, v in zip(starts, voices):
        i = int((s + LEAD) * audio.SR)
        track[i:i + len(v)] += v[: max(0, len(track) - i)]
    music = audio.make_music(total + 0.5, cues=starts[1:], seed=hash(script.get("key", "")) % 3)
    mixed = audio.mix(track, music, float(vcfg.get("music_gain", 0.35)))
    wav = work / "audio.wav"
    audio.write_wav(wav, mixed[: int(total * audio.SR)])

    # 3) Hình
    log.info("Dựng %d cảnh, tổng %.1f giây...", len(lengths), total)
    files = render.render_all(script, lengths, work, fps=fps, workers=vcfg.get("workers"), channel=channel)

    # 4) Ghép
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{Path(f).name}'\n" for f in files), encoding="utf-8")
    ff = render.ffmpeg_exe()
    vonly = work / "video_only.mp4"
    subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    str(vonly)], check=True, cwd=str(work))
    tmp = out_path.with_name(out_path.stem + ".tmp.mp4")
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(vonly), "-i", str(wav), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(tmp)],
                   check=True)
    tmp.replace(out_path)
    if not vcfg.get("keep_work", False):
        shutil.rmtree(work, ignore_errors=True)
    log.info("Xong %s (%.1fs video, mất %.0fs)", out_path.name, total, time.time() - t0)
    return out_path, total
