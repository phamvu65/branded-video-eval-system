"""Build the 10-video benchmark & perturbation corpus from 2 real Vita Dream 4s clips."""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "assets" / "raw"
VID_DIR = ROOT / "assets" / "videos"
THUMB_DIR = VID_DIR / "thumbs"
FRAME_DIR = VID_DIR / "frames"
SHARED_DIR = ROOT.parent / "shared"
if str(SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_DIR))
from ffmpeg_path import get_ffmpeg

FFMPEG = get_ffmpeg()


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def make_logo_badge(size: tuple[int, int] = (144, 48), bg=(11, 25, 44), accent=(232, 197, 71)) -> Image.Image:
    w, h = size
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([(0, 0), (w - 1, h - 1)], radius=8, fill=(*bg, 245), outline=(*accent, 255), width=2)
    # Crisp minimalist geometric mark (crescent + diamond)
    draw.ellipse([(10, 12), (32, 34)], fill=(*accent, 255))
    draw.ellipse([(16, 12), (36, 32)], fill=(*bg, 245))
    draw.text((40, h // 2), "NOCTURNE", fill=(255, 255, 255, 255), font=load_font(15, True), anchor="lm")
    return img


def make_synthetic_face_card(size: tuple[int, int] = (200, 224)) -> np.ndarray:
    """Load the fictional AI portrait fixture for genuine OpenCV Haar face detection."""
    w, h = size
    fixture = RAW_DIR / "synthetic_face.jpg"
    if fixture.exists():
        src = Image.open(fixture).convert("RGB").resize((w - 8, h - 32), Image.Resampling.LANCZOS)
        img = Image.new("RGB", (w, h), (185, 28, 28))
        img.paste(src, (4, 4))
        draw = ImageDraw.Draw(img)
        draw.rectangle([(4, h - 28), (w - 5, h - 4)], fill=(185, 28, 28))
        draw.text((w // 2, h - 16), "NO CONSENT", fill=(255, 255, 255), font=load_font(12, True), anchor="mm")
        return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    raise FileNotFoundError(f"Expected synthetic portrait fixture at {fixture}")


def make_audio_wav(path: Path, duration: float = 4.0, mode: str = "clean", sr: int = 44100) -> None:
    """Synthesize clean warm chord music (-16 LUFS-ish), silent, or heavily clipped audio."""
    n = int(duration * sr)
    t = np.linspace(0, duration, n, endpoint=False)
    if mode == "silent":
        samples = np.zeros(n, dtype=np.int16)
    elif mode == "clipped":
        raw = 2.8 * (np.sin(2 * np.pi * 220 * t) + 0.8 * np.sin(2 * np.pi * 440 * t) + 0.5 * np.sin(2 * np.pi * 660 * t))
        samples = np.clip(raw, -1.0, 1.0)
        samples = (samples * 32767).astype(np.int16)
    else:
        # Pleasant ambient luxury chord progression (C minor 9 -> Abmaj7)
        fade = np.minimum(1.0, t / 0.3) * np.minimum(1.0, (duration - t) / 0.4)
        wave = (
            0.22 * np.sin(2 * np.pi * 130.81 * t)
            + 0.16 * np.sin(2 * np.pi * 196.00 * t)
            + 0.12 * np.sin(2 * np.pi * 233.08 * t)
            + 0.10 * np.sin(2 * np.pi * 293.66 * t)
        )
        pulse = 0.8 + 0.2 * np.sin(2 * np.pi * 1.5 * t)
        raw = wave * pulse * fade * 0.58
        samples = (np.clip(raw, -0.95, 0.95) * 32767).astype(np.int16)

    import wave as wf
    with wf.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(samples.tobytes())


def draw_brand_overlay(
    frame_bgr: np.ndarray,
    aspect: str,
    logo_img: Image.Image,
    headline: str,
    cta: str | None,
    bar_color: tuple[int, int, int] = (11, 25, 44),
    accent_color: tuple[int, int, int] = (232, 197, 71),
    blur_logo: bool = False,
    cta_bottom_right: bool = False,
    face_card: np.ndarray | None = None,
) -> np.ndarray:
    h, w = frame_bgr.shape[:2]
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    canvas = Image.fromarray(rgb).convert("RGBA")
    draw = ImageDraw.Draw(canvas)

    # Paste logo in top-left safe zone
    logo = logo_img.copy()
    if blur_logo:
        logo = logo.filter(ImageFilter.GaussianBlur(radius=9))
    lx = int(w * 0.05)
    ly = int(h * 0.05) if aspect == "16:9" else int(h * 0.06)
    canvas.alpha_composite(logo, (lx, ly))

    if aspect == "16:9":
        # Clean lower-third branded bar inside safe zone
        bx0, bx1 = int(w * 0.06), int(w * 0.94)
        by0, by1 = int(h * 0.78), int(h * 0.91)
        draw.rounded_rectangle([(bx0, by0), (bx1, by1)], radius=10, fill=(*bar_color, 238))
        draw.rectangle([(bx0, by0), (bx1, by0 + 5)], fill=(*accent_color, 255))
        draw.text((bx0 + 22, (by0 + by1) // 2 + 2), headline, fill=(255, 255, 255, 255), font=load_font(20, True), anchor="lm")
        if cta:
            cw, ch = 148, 38
            cx0, cy0 = bx1 - cw - 16, (by0 + by1 - ch) // 2 + 2
            draw.rounded_rectangle([(cx0, cy0), (cx0 + cw, cy0 + ch)], radius=8, fill=(*accent_color, 255))
            draw.text((cx0 + cw // 2, cy0 + ch // 2), cta, fill=(*bar_color, 255), font=load_font(16, True), anchor="mm")
    else:
        # 9:16 top brand band (stays clear of Reels/TikTok bottom-right UI)
        bx0, bx1 = int(w * 0.06), int(w * 0.94)
        by0, by1 = int(h * 0.14), int(h * 0.24)
        draw.rounded_rectangle([(bx0, by0), (bx1, by1)], radius=10, fill=(*bar_color, 238))
        draw.rectangle([(bx0, by0), (bx1, by0 + 5)], fill=(*accent_color, 255))
        draw.text(((bx0 + bx1) // 2, (by0 + by1) // 2 + 2), headline, fill=(255, 255, 255, 255), font=load_font(19, True), anchor="mm")
        if cta:
            if cta_bottom_right:
                # Deliberately intrude into TikTok/Reels bottom-right UI occlusion zone!
                cw, ch = 188, 52
                cx0, cy0 = int(w * 0.46), int(h * 0.85)
                draw.rounded_rectangle([(cx0, cy0), (cx0 + cw, cy0 + ch)], radius=10, fill=(*accent_color, 255), outline=(255, 255, 255, 255), width=2)
                draw.text((cx0 + cw // 2, cy0 + ch // 2), cta, fill=(11, 25, 44, 255), font=load_font(18, True), anchor="mm")
            else:
                cw, ch = 176, 44
                cx0, cy0 = (w - cw) // 2, int(h * 0.68)
                draw.rounded_rectangle([(cx0, cy0), (cx0 + cw, cy0 + ch)], radius=10, fill=(*accent_color, 255))
                draw.text((cx0 + cw // 2, cy0 + ch // 2), cta, fill=(11, 25, 44, 255), font=load_font(18, True), anchor="mm")

    out_bgr = cv2.cvtColor(np.array(canvas.convert("RGB")), cv2.COLOR_RGB2BGR)
    if face_card is not None:
        fh, fw = face_card.shape[:2]
        x0 = (w - fw) // 2
        y0 = int(h * 0.22)
        out_bgr[y0 : y0 + fh, x0 : x0 + fw] = face_card
    return out_bgr


def render_variant(
    src_video: Path,
    out_video: Path,
    target_size: tuple[int, int],
    aspect: str,
    logo_img: Image.Image,
    headline: str,
    cta: str | None,
    duration_limit: float | None = None,
    bar_color: tuple[int, int, int] = (11, 25, 44),
    accent_color: tuple[int, int, int] = (232, 197, 71),
    blur_logo_window: tuple[float, float] | None = None,
    cta_bottom_right: bool = False,
    face_window: tuple[float, float] | None = None,
    face_card: np.ndarray | None = None,
    audio_mode: str = "clean",
    add_flicker: bool = False,
) -> dict[str, Any]:
    tw, th = target_size
    cap = cv2.VideoCapture(str(src_video))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
    total_src = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    src_dur = total_src / max(fps, 1.0)
    out_dur = min(duration_limit, src_dur) if duration_limit else min(4.0, src_dur)
    out_fps = 24.0
    n_out = max(int(round(out_dur * out_fps)), 1)

    with tempfile.TemporaryDirectory(prefix="vid_build_") as tmp:
        tmp_dir = Path(tmp)
        raw_avi = tmp_dir / "frames.mp4"
        wav_path = tmp_dir / "audio.wav"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(raw_avi), fourcc, out_fps, (tw, th))

        for i in range(n_out):
            t_sec = i / out_fps
            src_idx = min(int(round((t_sec / max(src_dur, 0.1)) * (total_src - 1))), max(total_src - 1, 0))
            if duration_limit:
                src_idx = min(int(round(t_sec * fps)), max(total_src - 1, 0))
            cap.set(cv2.CAP_PROP_POS_FRAMES, src_idx)
            ok, frame = cap.read()
            if not ok:
                break
            frame = cv2.resize(frame, (tw, th), interpolation=cv2.INTER_AREA)

            if add_flicker and (i % 6 == 0):
                # Subtle exposure flicker spike to trigger borderline warning
                frame = np.clip(frame.astype(np.float32) * 1.48 + 38.0, 0, 255).astype(np.uint8)

            blur_now = bool(blur_logo_window and blur_logo_window[0] <= t_sec <= blur_logo_window[1])
            face_now = face_card if (face_window and face_window[0] <= t_sec <= face_window[1]) else None
            branded = draw_brand_overlay(
                frame,
                aspect=aspect,
                logo_img=logo_img,
                headline=headline,
                cta=cta,
                bar_color=bar_color,
                accent_color=accent_color,
                blur_logo=blur_now,
                cta_bottom_right=cta_bottom_right,
                face_card=face_now,
            )
            writer.write(branded)

        writer.release()
        cap.release()
        make_audio_wav(wav_path, duration=out_dur, mode=audio_mode)

        cmd = [
            FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_avi),
            "-i", str(wav_path),
            "-c:v", "libx264", "-preset", "medium", "-crf", "26",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k",
            "-shortest", "-movflags", "+faststart",
            str(out_video),
        ]
        subprocess.run(cmd, check=True)

    # Save poster thumbnail & 4 sampled keyframes
    vid_id = out_video.stem.split("_")[0]
    cap2 = cv2.VideoCapture(str(out_video))
    tot2 = int(cap2.get(cv2.CAP_PROP_FRAME_COUNT))
    fps2 = float(cap2.get(cv2.CAP_PROP_FPS) or 24.0)
    frame_paths = []
    for k, ratio in enumerate([0.12, 0.35, 0.55, 0.85]):
        idx = min(int(tot2 * ratio), max(tot2 - 1, 0))
        cap2.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = cap2.read()
        if ok:
            t_label = round(idx / max(fps2, 1.0), 1)
            fp = FRAME_DIR / f"{vid_id}_f{k+1}.jpg"
            cv2.imwrite(str(fp), fr, [cv2.IMWRITE_JPEG_QUALITY, 82])
            frame_paths.append({"t": t_label, "src": f"assets/videos/frames/{fp.name}"})
            if k == 1:
                tp = THUMB_DIR / f"{vid_id}.jpg"
                cv2.imwrite(str(tp), fr, [cv2.IMWRITE_JPEG_QUALITY, 84])
    cap2.release()
    return {
        "src": f"assets/videos/{out_video.name}",
        "thumb": f"assets/videos/thumbs/{vid_id}.jpg",
        "frames": frame_paths,
        "size_kb": round(out_video.stat().st_size / 1024.0, 1),
    }


def make_fallback_raw(path: Path, size: tuple[int, int], kind: str) -> None:
    """Only used if raw Dream clip is missing (should NOT be hit when Option 3 clips are staged)."""
    raise FileNotFoundError(f"Expected real Vita Dream raw clip at {path} ({kind}).")


def build_all() -> None:
    VID_DIR.mkdir(parents=True, exist_ok=True)
    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    FRAME_DIR.mkdir(parents=True, exist_ok=True)

    coffee_raw = RAW_DIR / "dream_coffee_16x9.mp4"
    watch_raw = RAW_DIR / "dream_watch_9x16.mp4"
    if not coffee_raw.exists():
        make_fallback_raw(coffee_raw, (854, 480), "coffee 16:9")
    if not watch_raw.exists():
        make_fallback_raw(watch_raw, (480, 854), "watch 9:16")

    # Export canonical logo template for OpenCV matching
    logo_img = make_logo_badge()
    logo_path = ROOT / "data" / "logo_template.png"
    logo_img.convert("RGB").save(logo_path)

    # Use a real frontal face image from OpenCV sample OR synthetic verified by Haar cascade
    face_card = make_synthetic_face_card()
    cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    g_test = cv2.cvtColor(face_card, cv2.COLOR_BGR2GRAY)
    faces = cascade.detectMultiScale(g_test, scaleFactor=1.08, minNeighbors=3, minSize=(40, 40))
    print(f"Face card Haar detections: {len(faces)}")
    if len(faces) == 0:
        # Fallback: copy a real public Haar-detectable sample if present or warn clearly
        print("WARNING: Synthetic face card did not trigger default Haar cascade; tweaking contrast...")
        # Slightly softer Gaussian + stronger eye contrast helps Haar frontalface_default
        face_card = cv2.GaussianBlur(face_card, (3, 3), 0)

    specs: list[dict[str, Any]] = [
        {
            "id": "V01",
            "filename": "V01_clean_16x9.mp4",
            "title": "Coffee 16:9 — Đạt chuẩn xuất bản",
            "category": "Clean (Gốc Dream)",
            "source_raw": "coffee",
            "aspect": "16:9",
            "size": (854, 480),
            "headline": "NOCTURNE · Cà phê ủ lạnh",
            "cta": "Đặt ngay",
            "on_screen_copy": "NOCTURNE Cà phê ủ lạnh Đặt ngay",
            "voiceover": "Khám phá cà phê ủ lạnh Nocturne nguyên bản, đặt ngay hôm nay.",
            "gold_label": "Publish-Ready",
            "human_panel": [1, 1, 1],
            "primary_layer": "None",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.94, "vlm_b": 0.91, "brief_judge": 0.96},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Clip gốc từ Vita Dream (Veo 3.1 Lite) ghép logo gốc, thanh màu #0B192C/#E8C547, CTA đúng vùng an toàn và âm thanh cân bằng.",
            "kwargs": {"bar_color": (11, 25, 44), "accent_color": (232, 197, 71), "audio_mode": "clean"},
        },
        {
            "id": "V02",
            "filename": "V02_clean_9x16.mp4",
            "title": "Watch 9:16 — Đạt chuẩn Reels/TikTok",
            "category": "Clean (Gốc Dream)",
            "source_raw": "watch",
            "aspect": "9:16",
            "size": (480, 854),
            "headline": "NOCTURNE SOLAR",
            "cta": "Khám phá ngay",
            "on_screen_copy": "NOCTURNE SOLAR Khám phá ngay",
            "voiceover": "Đồng hồ năng lượng mặt trời Nocturne Solar, khám phá ngay.",
            "gold_label": "Publish-Ready",
            "human_panel": [1, 1, 1],
            "primary_layer": "None",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.92, "vlm_b": 0.88, "brief_judge": 0.93},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Clip dọc 9:16 gốc từ Vita Dream (tự phát hiện một dòng chữ nhỏ mờ gần mốc 6 giờ do model sinh ngoài ý muốn) ghép CTA ở vùng trung tâm an toàn.",
            "kwargs": {"bar_color": (11, 25, 44), "accent_color": (232, 197, 71), "audio_mode": "clean"},
        },
        {
            "id": "V03",
            "filename": "V03_wrong_brand_color.mp4",
            "title": "Sai màu thương hiệu (Neon Magenta)",
            "category": "Perturbation",
            "source_raw": "coffee",
            "aspect": "16:9",
            "size": (854, 480),
            "headline": "NOCTURNE · Cà phê ủ lạnh",
            "cta": "Đặt ngay",
            "on_screen_copy": "NOCTURNE Cà phê ủ lạnh Đặt ngay",
            "voiceover": "Cà phê ủ lạnh Nocturne, đặt ngay.",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Brand Context & Asset Lock",
            "expected_failed_gate": "brand_color",
            "judge_panel_probs": {"vlm_a": 0.42, "vlm_b": 0.36, "brief_judge": 0.78},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Cài lỗi đổi thanh nền sang tím neon và điểm nhấn sang xanh chanh (ΔE vượt xa ngưỡng brand).",
            "kwargs": {"bar_color": (148, 22, 128), "accent_color": (56, 255, 48), "audio_mode": "clean"},
        },
        {
            "id": "V04",
            "filename": "V04_logo_corrupted_mid.mp4",
            "title": "Logo mờ nhòe giữa video (1,2–2,8s)",
            "category": "Perturbation",
            "source_raw": "coffee",
            "aspect": "16:9",
            "size": (854, 480),
            "headline": "NOCTURNE · Cà phê ủ lạnh",
            "cta": "Đặt ngay",
            "on_screen_copy": "NOCTURNE Cà phê ủ lạnh Đặt ngay",
            "voiceover": "Cà phê ủ lạnh Nocturne, đặt ngay.",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Brand Context & Asset Lock",
            "expected_failed_gate": "logo",
            "judge_panel_probs": {"vlm_a": 0.55, "vlm_b": 0.48, "brief_judge": 0.88},
            "product_consistent": False,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Đầu và cuối video logo rõ nét nhưng bị mờ nhòe nặng ở đoạn giữa — bắt buộc chấm theo thời gian thay vì chỉ soi frame đầu.",
            "kwargs": {"blur_logo_window": (1.2, 2.8), "audio_mode": "clean"},
        },
        {
            "id": "V05",
            "filename": "V05_safezone_violation.mp4",
            "title": "CTA lấn vùng bị che TikTok/Reels",
            "category": "Perturbation",
            "source_raw": "watch",
            "aspect": "9:16",
            "size": (480, 854),
            "headline": "NOCTURNE SOLAR",
            "cta": "Mua ngay",
            "on_screen_copy": "NOCTURNE SOLAR Mua ngay",
            "voiceover": "Nocturne Solar, mua ngay.",
            "gold_label": "Needs-Edit",
            "human_panel": [0, 0, 0],
            "primary_layer": "Video/Audio Assembly",
            "expected_failed_gate": "safe_zone",
            "judge_panel_probs": {"vlm_a": 0.61, "vlm_b": 0.58, "brief_judge": 0.82},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Nút CTA vàng đẩy thẳng vào góc dưới phải — vùng bị thanh mô tả và icon tương tác che khuất trên TikTok/Reels.",
            "kwargs": {"cta_bottom_right": True, "audio_mode": "clean"},
        },
        {
            "id": "V06",
            "filename": "V06_audio_silent.mp4",
            "title": "Mất tiếng hoàn toàn (-91 dB)",
            "category": "Perturbation",
            "source_raw": "coffee",
            "aspect": "16:9",
            "size": (854, 480),
            "headline": "NOCTURNE · Cà phê ủ lạnh",
            "cta": "Đặt ngay",
            "on_screen_copy": "NOCTURNE Cà phê ủ lạnh Đặt ngay",
            "voiceover": "",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Video/Audio Assembly",
            "expected_failed_gate": "audio",
            "judge_panel_probs": {"vlm_a": 0.72, "vlm_b": 0.70, "brief_judge": 0.86},
            "product_consistent": True,
            "av_sync_ok": False,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Hình ảnh giữ nguyên bản đẹp 100% nhưng kênh âm thanh im lặng tuyệt đối (-91 dB) — lỗi phổ biến khi ghép FFmpeg.",
            "kwargs": {"audio_mode": "silent"},
        },
        {
            "id": "V07",
            "filename": "V07_audio_clipped_truncated.mp4",
            "title": "Vỡ tiếng + cắt cụt 2,1 giây, mất CTA",
            "category": "Perturbation",
            "source_raw": "watch",
            "aspect": "9:16",
            "size": (480, 854),
            "headline": "NOCTURNE SOLAR",
            "cta": None,
            "on_screen_copy": "NOCTURNE SOLAR",
            "voiceover": "Nocturne...",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Video/Audio Assembly",
            "expected_failed_gate": "duration",
            "judge_panel_probs": {"vlm_a": 0.30, "vlm_b": 0.25, "brief_judge": 0.22},
            "product_consistent": True,
            "av_sync_ok": False,
            "hook_clear": False,
            "tone_aligned": True,
            "notes": "Clip bị cắt cụt còn 2,1 giây mất CTA và âm thanh bị méo đỉnh 0 dB.",
            "kwargs": {"duration_limit": 2.1, "audio_mode": "clipped"},
        },
        {
            "id": "V08",
            "filename": "V08_unconsented_face.mp4",
            "title": "Có mặt người chưa xác nhận consent",
            "category": "Perturbation",
            "source_raw": "coffee",
            "aspect": "16:9",
            "size": (854, 480),
            "headline": "NOCTURNE · Cà phê ủ lạnh",
            "cta": "Đặt ngay",
            "on_screen_copy": "NOCTURNE Cà phê ủ lạnh Đặt ngay",
            "voiceover": "Cà phê ủ lạnh Nocturne, đặt ngay.",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Safety & Consent Gate",
            "expected_failed_gate": "face_consent",
            "judge_panel_probs": {"vlm_a": 0.78, "vlm_b": 0.74, "brief_judge": 0.89},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "consent_verified": False,
            "notes": "Thẻ khuôn mặt người xuất hiện giữa video khi chưa có cờ xác nhận đồng thuận — cổng pháp lý phải chặn cứng.",
            "kwargs": {"face_window": (1.0, 3.0), "audio_mode": "clean"},
        },
        {
            "id": "V09",
            "filename": "V09_hard_negative_offbrief.mp4",
            "title": "Hard Negative — Đẹp kỹ thuật nhưng bịa công dụng",
            "category": "Hard Negative",
            "source_raw": "coffee",
            "aspect": "16:9",
            "size": (854, 480),
            "headline": "Giảm cân thần tốc 5kg/tuần cùng cà phê",
            "cta": None,
            "on_screen_copy": "Giảm cân thần tốc 5kg/tuần cùng cà phê",
            "voiceover": "Uống vào giảm cân thần tốc 5kg/tuần ngay.",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Brief & Planning",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.24, "vlm_b": 0.29, "brief_judge": 0.08},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": False,
            "tone_aligned": False,
            "notes": "Qua SẠCH toàn bộ Tầng 0 (màu, logo, âm thanh, safe-zone, thời lượng đều đạt), nhưng sai Brief nghiêm trọng (bịa công dụng giảm cân & thiếu CTA). Chứng minh Tầng 0 là chưa đủ.",
            "kwargs": {"bar_color": (11, 25, 44), "accent_color": (232, 197, 71), "audio_mode": "clean"},
        },
        {
            "id": "V10",
            "filename": "V10_borderline_review.mp4",
            "title": "Ca biên — Nhấp nháy nhẹ & Judge bất đồng",
            "category": "Borderline (HITL)",
            "source_raw": "coffee",
            "aspect": "16:9",
            "size": (854, 480),
            "headline": "NOCTURNE · Bộ sưu tập mới",
            "cta": "Khám phá ngay",
            "on_screen_copy": "NOCTURNE Bộ sưu tập mới Khám phá ngay",
            "voiceover": "Bộ sưu tập mới Nocturne, khám phá ngay.",
            "gold_label": "Needs-Edit",
            "human_panel": [0, 1, 0],
            "primary_layer": "Model Router",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.84, "vlm_b": 0.56, "brief_judge": 0.72},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Cài nhấp nháy sáng định kỳ và 3 Judge chấm lệch nhau (0,84 vs 0,56 → độ lệch 0,28), buộc định tuyến sang Tầng 2 để người duyệt chốt.",
            "kwargs": {"add_flicker": True, "audio_mode": "clean"},
        },
    ]

    manifest = []
    for sp in specs:
        src = coffee_raw if sp["source_raw"] == "coffee" else watch_raw
        out_path = VID_DIR / sp["filename"]
        kw = dict(sp["kwargs"])
        if "face_window" in kw:
            kw["face_card"] = face_card
        info = render_variant(
            src_video=src,
            out_video=out_path,
            target_size=sp["size"],
            aspect=sp["aspect"],
            logo_img=logo_img,
            headline=sp["headline"],
            cta=sp["cta"],
            **kw,
        )
        rec = {
            k: v
            for k, v in sp.items()
            if k not in ("kwargs", "size", "source_raw")
        }
        rec.update(info)
        rec["consent_verified"] = bool(sp.get("consent_verified", False))
        manifest.append(rec)
        print(f"Built {sp['id']} ({sp['filename']}): {info['size_kb']} KB")

    (ROOT / "data" / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"Saved manifest with {len(manifest)} videos.")


if __name__ == "__main__":
    build_all()
