"""Generate Vietnamese voiceovers (gTTS) + soft warm background music
and remux them into the 9 branded demo videos (-c:v copy, 0 extra Dream credits).

Preserves:
- V03, V11, V14, V15: authentic commercial audio from d:\\Downloads\\Viên ngậm gừng\\Video\\
- V12: intentional -91 dB silence perturbation (must fail Tier-0 audio gate)
- V13: intentional 4.0s clipped 0 dB perturbation (must fail Tier-0 duration & audio gates)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import wave as wf
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
VID_DIR = ROOT / "assets" / "videos"
TTS_DIR = ROOT / "assets" / "raw" / "ginger" / "tts"
SHARED_DIR = ROOT.parent / "shared"
if str(SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_DIR))
from ffmpeg_path import get_ffmpeg

FFMPEG = get_ffmpeg()

VOICE_SPECS = {
    "V01": (
        "V01_hybrid_9x16_15s.mp4",
        "Trời trở lạnh hay ngồi điều hòa dễ khô rát cổ họng? Thử ngay Viên ngậm Gừng Dòi Tím Thiên Tâm Phúc, gừng tươi thảo mộc, ấm cổ dịu họng. Bấm đặt ngay nhé.",
    ),
    "V02": (
        "V02_hybrid_16x9_15s.mp4",
        "Một tách trà gừng ấm cùng Viên ngậm Gừng Dòi Tím Thiên Tâm Phúc mỗi ngày. Vị gừng thanh cay nhẹ, tiện mang đi làm hay đi xa. Bấm khám phá ngay.",
    ),
    "V04": (
        "V04_hailuo_cozy_badtext_15s.mp4",
        "Viên ngậm Gừng Dòi Tím Thiên Tâm Phúc bên tách trà nóng ngày mưa, hương gừng ấm dịu cổ họng tức thì. Đặt ngay hôm nay.",
    ),
    "V05": (
        "V05_hailuo_macro_badtext_15s.mp4",
        "Mở hũ Viên ngậm Gừng Dòi Tím Thiên Tâm Phúc, từng viên gừng phủ đường thanh nhẹ, thơm nồng tự nhiên. Nhấn mua ngay nhé.",
    ),
    "V06": (
        "V06_hailuo_giftbox_badtext_15s.mp4",
        "Hộp quà ba hũ Viên ngậm Gừng Dòi Tím tinh tế, thích hợp biếu tặng người thân mùa giao mùa. Khám phá ngay.",
    ),
    "V07": (
        "V07_dream_offbrand_neon_15s.mp4",
        "Kẹo gừng phong cách mới rực rỡ sắc màu, năng lượng bùng nổ cho mọi cuộc vui. Đặt ngay hôm nay!",
    ),
    "V08": (
        "V08_borderline_flicker_15s.mp4",
        "Viên ngậm Gừng Dòi Tím Thiên Tâm Phúc phiên bản mới, vị cay ấm tự nhiên giúp dịu cổ họng nhanh chóng. Bấm xem giỏ hàng ngay.",
    ),
    "V09": (
        "V09_hard_negative_medical_claim_15s.mp4",
        "Chỉ cần ngậm là chữa khỏi ho một trăm phần trăm, trị dứt điểm viêm họng ngay sau một viên duy nhất, không cần dùng thêm gì khác!",
    ),
    "V10": (
        "V10_logo_blur_mid_15s.mp4",
        "Viên ngậm Gừng Dòi Tím Thiên Tâm Phúc, gừng tươi thảo mộc ấm cổ dịu họng mỗi ngày. Đặt ngay hôm nay.",
    ),
}


def make_soft_music_wav(path: Path, duration: float = 15.0, upbeat: bool = False, sr: int = 44100) -> None:
    """Gentle warm chord bed at low level underneath speech with smooth fade in/out."""
    n = max(int(duration * sr), 1)
    t = np.linspace(0, duration, n, endpoint=False)
    fade = np.minimum(1.0, t / 0.8) * np.minimum(1.0, (duration - t) / 1.2)

    if upbeat:
        chords = [
            (0.0, 3.75, [261.63, 329.63, 392.00, 493.88]),
            (3.75, 7.5, [220.00, 261.63, 329.63, 392.00]),
            (7.5, 11.25, [174.61, 220.00, 261.63, 329.63]),
            (11.25, 15.0, [196.00, 246.94, 293.66, 392.00]),
        ]
        pulse_hz = 2.0
    else:
        chords = [
            (0.0, 3.75, [146.83, 220.00, 277.18, 329.63]),
            (3.75, 7.5, [123.47, 185.00, 220.00, 293.66]),
            (7.5, 11.25, [196.00, 246.94, 293.66, 369.99]),
            (11.25, 15.0, [110.00, 164.81, 220.00, 277.18]),
        ]
        pulse_hz = 0.5

    sig = np.zeros(n, dtype=np.float32)
    for t0, t1, freqs in chords:
        m = (t >= t0) & (t < t1)
        lt = t[m] - t0
        env = np.minimum(1.0, lt / 0.35) * np.minimum(1.0, (t1 - t0 - lt) / 0.45)
        chord_sig = np.zeros_like(lt)
        for fi, freq in enumerate(freqs):
            chord_sig += (0.28 / (fi + 1) ** 0.45) * (
                0.78 * np.sin(2 * np.pi * freq * lt)
                + 0.16 * np.sin(2 * np.pi * 2 * freq * lt)
            )
        sig[m] += chord_sig * env

    pulse = 0.86 + 0.14 * np.sin(2 * np.pi * pulse_hz * t)
    sig = sig * pulse * fade * 0.22
    samples = (np.clip(sig, -0.8, 0.8) * 32767).astype(np.int16)

    with wf.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(samples.tobytes())


def probe_duration(media_path: Path) -> float:
    res = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(media_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", res.stderr)
    if not m:
        return 15.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def probe_vol(media_path: Path) -> tuple[str, str]:
    res = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(media_path), "-af", "volumedetect", "-vn", "-f", "null", "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    mm = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", res.stderr)
    mx = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", res.stderr)
    return (mm.group(1) if mm else "?", mx.group(1) if mx else "?")


def remux_with_voice_and_music(mp4_path: Path, voice_mp3: Path, music_wav: Path, dur: float, tempo: float) -> None:
    with tempfile.TemporaryDirectory(prefix="audio_mix_") as tmp:
        out_tmp = Path(tmp) / mp4_path.name
        fc = (
            f"[1:a]aresample=44100,atempo={tempo:.2f},adelay=300|300,volume=1.35,apad[v];"
            "[2:a]aresample=44100,volume=0.52[m];"
            "[v][m]amix=inputs=2:duration=longest:dropout_transition=2,alimiter=limit=0.82[aout]"
        )
        cmd = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(mp4_path),
            "-i", str(voice_mp3),
            "-i", str(music_wav),
            "-filter_complex", fc,
            "-map", "0:v:0",
            "-map", "[aout]",
            "-t", f"{dur:.2f}",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "96k",
            "-movflags", "+faststart",
            str(out_tmp),
        ]
        subprocess.run(cmd, check=True)
        shutil.copy2(out_tmp, mp4_path)


def remux_with_fallback_real_audio(vid_id: str, mp4_path: Path, dur: float) -> None:
    dl = Path(r"d:\Downloads")
    ginger = next(p for p in dl.iterdir() if p.is_dir() and "gừng" in p.name and "Viên" in p.name) / "Video"
    src_map = {"V01": "VD13.mp4", "V02": "vd4.mp4", "V04": "VD14.mp4", "V05": "VD13.mp4", "V06": "vd4.mp4", "V07": "VD14.mp4", "V08": "VD13.mp4", "V09": "VD14.mp4", "V10": "VD13.mp4"}
    audio_src = ginger / src_map.get(vid_id, "VD13.mp4")
    with tempfile.TemporaryDirectory(prefix="audio_fb_") as tmp:
        out_tmp = Path(tmp) / mp4_path.name
        cmd = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(mp4_path),
            "-ss", "0.0", "-t", f"{dur:.2f}",
            "-i", str(audio_src),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy",
            "-af", "alimiter=limit=0.82",
            "-c:a", "aac", "-b:a", "96k",
            "-shortest", "-movflags", "+faststart",
            str(out_tmp),
        ]
        subprocess.run(cmd, check=True)
        shutil.copy2(out_tmp, mp4_path)


def main() -> None:
    TTS_DIR.mkdir(parents=True, exist_ok=True)
    use_gtts = True
    try:
        from gtts import gTTS
    except Exception:
        use_gtts = False
        print("gTTS unavailable; using fallback real audio from Downloads folder.")

    for vid_id, (filename, text) in VOICE_SPECS.items():
        mp4_path = VID_DIR / filename
        if not mp4_path.exists():
            print(f"SKIP missing {mp4_path}")
            continue
        dur = probe_duration(mp4_path)
        if use_gtts:
            voice_mp3 = TTS_DIR / f"{vid_id}_gtts.mp3"
            music_wav = TTS_DIR / f"{vid_id}_bed.wav"
            try:
                gTTS(text=text, lang="vi").save(str(voice_mp3))
                v_dur = probe_duration(voice_mp3)
                target_voice_max = max(dur - 0.9, 5.0)
                tempo = 1.08
                if v_dur / tempo > target_voice_max:
                    tempo = min(1.35, max(1.08, v_dur / target_voice_max))
                make_soft_music_wav(music_wav, duration=dur, upbeat=(vid_id == "V07"))
                remux_with_voice_and_music(mp4_path, voice_mp3, music_wav, dur, tempo)
                mn, mx = probe_vol(mp4_path)
                print(
                    f"OK {vid_id} ({filename}): gTTS={v_dur:.1f}s @ {tempo:.2f}x -> {v_dur/tempo:.1f}s | "
                    f"vol=({mn} dB / peak {mx} dB) | {mp4_path.stat().st_size/1024:.1f} KB"
                )
                continue
            except Exception as exc:
                print(f"WARN {vid_id} gTTS failed ({exc}); falling back to real source audio.")
        remux_with_fallback_real_audio(vid_id, mp4_path, dur)
        mn, mx = probe_vol(mp4_path)
        print(f"FALLBACK {vid_id} ({filename}): vol=({mn} dB / peak {mx} dB) | {mp4_path.stat().st_size/1024:.1f} KB")

    man_path = ROOT / "data" / "manifest.json"
    if man_path.exists():
        manifest = json.loads(man_path.read_text(encoding="utf-8"))
        for rec in manifest:
            vp = VID_DIR / rec["filename"]
            if vp.exists():
                rec["size_kb"] = round(vp.stat().st_size / 1024.0, 1)
            if rec["id"] in VOICE_SPECS:
                rec["voiceover"] = VOICE_SPECS[rec["id"]][1]
        man_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        print("Updated manifest.json sizes and voiceover text.")


if __name__ == "__main__":
    main()
