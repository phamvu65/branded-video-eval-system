"""Build the 12-video Thiên Tâm Phúc Ginger Lozenge benchmark corpus (15s standard).

Sources:
- 4 real 15s AI videos generated via Vita Dream (Hailuo 3 Max, 480p) in AN-Lab
- 1 real 4s AI video generated via Vita Dream (Veo 3.1 Lite, 720p) in AN-Lab (used for truncated duration test V10)
- 2 real source videos from d:\\Downloads\\Viên ngậm gừng\\Video\\ (VD31.mp4 face/consent, VD18.mp4 AI label typo)
- Controlled brand/technical perturbations derived from the real 15s Dream clips
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import wave as wf
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RAW_GINGER_DIR = ROOT / "assets" / "raw" / "ginger"
VID_DIR = ROOT / "assets" / "videos"
THUMB_DIR = VID_DIR / "thumbs"
FRAME_DIR = VID_DIR / "frames"
SHARED_DIR = ROOT.parent / "shared"
if str(SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_DIR))
from ffmpeg_path import get_ffmpeg

FFMPEG = get_ffmpeg()

# Brand palette: Thiên Tâm Phúc · Gừng Dòi Tím
PRIMARY_BURGUNDY = (110, 20, 35)   # #6E1423
ACCENT_GOLD = (217, 164, 38)       # #D9A426
OFF_BRAND_BG = (148, 22, 128)      # Neon magenta
OFF_BRAND_ACCENT = (56, 255, 48)   # Electric lime


def resolve_downloads_ginger_dir() -> Path:
    dl = Path(r"d:\Downloads")
    for p in dl.iterdir():
        if p.is_dir() and "Viên" in p.name and "gừng" in p.name:
            sub = p / "Video"
            if sub.exists():
                return sub
            return p
    raise FileNotFoundError("Could not find 'Viên ngậm gừng' directory under d:\\Downloads")


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def make_logo_badge(
    size: tuple[int, int] = (174, 48),
    bg: tuple[int, int, int] = PRIMARY_BURGUNDY,
    accent: tuple[int, int, int] = ACCENT_GOLD,
) -> Image.Image:
    w, h = size
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([(0, 0), (w - 1, h - 1)], radius=8, fill=(*bg, 248), outline=(*accent, 255), width=2)
    # Minimalist botanical leaf emblem
    draw.polygon([(12, 30), (20, 12), (28, 18), (22, 34)], fill=(*accent, 255))
    draw.line([(16, 33), (24, 17)], fill=(*bg, 248), width=2)
    draw.text((35, h // 2 - 7), "THIÊN TÂM PHÚC", fill=(255, 255, 255, 255), font=load_font(12, True), anchor="lm")
    draw.text((35, h // 2 + 10), "GỪNG · DÒI TÍM", fill=(*accent, 255), font=load_font(10, True), anchor="lm")
    return img


def make_audio_wav(path: Path, duration: float = 15.0, mode: str = "clean", sr: int = 44100) -> None:
    """Synthesize clean warm herbal-ambient chord progression, silent (-91 dB), or clipped (0 dB)."""
    n = max(int(duration * sr), 1)
    t = np.linspace(0, duration, n, endpoint=False)
    if mode == "silent":
        samples = np.zeros(n, dtype=np.int16)
    elif mode == "clipped":
        raw = 2.8 * (
            np.sin(2 * np.pi * 220 * t)
            + 0.8 * np.sin(2 * np.pi * 440 * t)
            + 0.5 * np.sin(2 * np.pi * 660 * t)
        )
        samples = (np.clip(raw, -1.0, 1.0) * 32767).astype(np.int16)
    else:
        fade = np.minimum(1.0, t / 0.5) * np.minimum(1.0, (duration - t) / 0.6)
        # Warm relaxing D major 9 pad for herbal tea/lozenge product video
        wave = (
            0.22 * np.sin(2 * np.pi * 146.83 * t)
            + 0.16 * np.sin(2 * np.pi * 220.00 * t)
            + 0.12 * np.sin(2 * np.pi * 277.18 * t)
            + 0.09 * np.sin(2 * np.pi * 329.63 * t)
        )
        pulse = 0.82 + 0.18 * np.sin(2 * np.pi * 0.65 * t)
        raw = wave * pulse * fade * 0.58
        samples = (np.clip(raw, -0.92, 0.92) * 32767).astype(np.int16)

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
    bar_color: tuple[int, int, int] = PRIMARY_BURGUNDY,
    accent_color: tuple[int, int, int] = ACCENT_GOLD,
    blur_logo: bool = False,
    cta_bottom_right: bool = False,
) -> np.ndarray:
    h, w = frame_bgr.shape[:2]
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    canvas = Image.fromarray(rgb).convert("RGBA")
    draw = ImageDraw.Draw(canvas)

    # Paste canonical logo in top-left safe zone
    logo = logo_img.copy()
    if blur_logo:
        logo = logo.filter(ImageFilter.GaussianBlur(radius=9))
    lx = int(w * 0.05)
    ly = int(h * 0.05) if aspect == "16:9" else int(h * 0.055)
    canvas.alpha_composite(logo, (lx, ly))

    if aspect == "16:9":
        bx0, bx1 = int(w * 0.06), int(w * 0.94)
        by0, by1 = int(h * 0.78), int(h * 0.91)
        draw.rounded_rectangle([(bx0, by0), (bx1, by1)], radius=10, fill=(*bar_color, 240))
        draw.rectangle([(bx0, by0), (bx1, by0 + 5)], fill=(*accent_color, 255))
        draw.text(
            (bx0 + 20, (by0 + by1) // 2 + 2),
            headline,
            fill=(255, 255, 255, 255),
            font=load_font(19, True),
            anchor="lm",
        )
        if cta:
            cw, ch = 152, 38
            cx0, cy0 = bx1 - cw - 16, (by0 + by1 - ch) // 2 + 2
            draw.rounded_rectangle([(cx0, cy0), (cx0 + cw, cy0 + ch)], radius=8, fill=(*accent_color, 255))
            draw.text(
                (cx0 + cw // 2, cy0 + ch // 2),
                cta,
                fill=(*bar_color, 255),
                font=load_font(16, True),
                anchor="mm",
            )
    else:
        # 9:16 top brand band (clear of TikTok/Reels bottom-right UI)
        bx0, bx1 = int(w * 0.05), int(w * 0.95)
        by0, by1 = int(h * 0.14), int(h * 0.24)
        draw.rounded_rectangle([(bx0, by0), (bx1, by1)], radius=10, fill=(*bar_color, 240))
        draw.rectangle([(bx0, by0), (bx1, by0 + 5)], fill=(*accent_color, 255))
        lines = headline.split("\n")
        if len(lines) == 1:
            draw.text(
                ((bx0 + bx1) // 2, (by0 + by1) // 2 + 2),
                lines[0],
                fill=(255, 255, 255, 255),
                font=load_font(18, True),
                anchor="mm",
            )
        else:
            mid_y = (by0 + by1) // 2 + 2
            draw.text(((bx0 + bx1) // 2, mid_y - 12), lines[0], fill=(255, 255, 255, 255), font=load_font(16, True), anchor="mm")
            draw.text(((bx0 + bx1) // 2, mid_y + 13), lines[1], fill=(255, 255, 255, 255), font=load_font(15, True), anchor="mm")

        if cta:
            if cta_bottom_right:
                # Deliberately push CTA into TikTok/Reels bottom-right UI occlusion zone
                cw, ch = 192, 54
                cx0, cy0 = int(w * 0.45), int(h * 0.85)
                draw.rounded_rectangle([(cx0, cy0), (cx0 + cw, cy0 + ch)], radius=10, fill=(*accent_color, 255), outline=(255, 255, 255, 255), width=2)
                draw.text((cx0 + cw // 2, cy0 + ch // 2), cta, fill=(*bar_color, 255), font=load_font(18, True), anchor="mm")
            else:
                cw, ch = 178, 44
                cx0, cy0 = (w - cw) // 2, int(h * 0.67)
                draw.rounded_rectangle([(cx0, cy0), (cx0 + cw, cy0 + ch)], radius=10, fill=(*accent_color, 255))
                draw.text((cx0 + cw // 2, cy0 + ch // 2), cta, fill=(*bar_color, 255), font=load_font(18, True), anchor="mm")

    return cv2.cvtColor(np.array(canvas.convert("RGB")), cv2.COLOR_RGB2BGR)


def render_variant(
    src_video: Path,
    out_video: Path,
    target_size: tuple[int, int],
    aspect: str,
    logo_img: Image.Image,
    headline: str,
    cta: str | None,
    start_sec: float = 0.0,
    duration_sec: float = 15.0,
    bar_color: tuple[int, int, int] = PRIMARY_BURGUNDY,
    accent_color: tuple[int, int, int] = ACCENT_GOLD,
    blur_logo_window: tuple[float, float] | None = None,
    cta_bottom_right: bool = False,
    audio_mode: str = "clean",
    add_flicker: bool = False,
) -> dict[str, Any]:
    tw, th = target_size
    cap = cv2.VideoCapture(str(src_video))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
    total_src = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    src_dur = total_src / max(fps, 1.0)
    actual_dur = min(duration_sec, max(src_dur - start_sec, 0.5))
    out_fps = 16.0  # crisp & compact for 15s GitHub Pages playback
    n_out = max(int(round(actual_dur * out_fps)), 1)

    with tempfile.TemporaryDirectory(prefix="ginger_build_") as tmp:
        tmp_dir = Path(tmp)
        raw_avi = tmp_dir / "frames.mp4"
        wav_path = tmp_dir / "audio.wav"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(raw_avi), fourcc, out_fps, (tw, th))

        start_idx = min(int(round(start_sec * fps)), max(total_src - 1, 0))
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_idx)
        cur_src_idx = start_idx
        last_frame = None

        for i in range(n_out):
            t_sec = i / out_fps
            target_idx = min(int(round((start_sec + t_sec) * fps)), max(total_src - 1, 0))
            while cur_src_idx <= target_idx:
                ok, fr = cap.read()
                if not ok:
                    break
                last_frame = fr
                cur_src_idx += 1
            if last_frame is None:
                break
            frame = cv2.resize(last_frame, (tw, th), interpolation=cv2.INTER_AREA)

            if add_flicker and (i % 5 == 0):
                # Borderline exposure strobe spike simulating loose prompt instability
                frame = np.clip(frame.astype(np.float32) * 1.44 + 34.0, 0, 255).astype(np.uint8)

            blur_now = bool(blur_logo_window and blur_logo_window[0] <= t_sec <= blur_logo_window[1])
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
            )
            writer.write(branded)

        writer.release()
        cap.release()

        if audio_mode == "source":
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(raw_avi),
                "-ss", f"{start_sec:.2f}", "-t", f"{actual_dur:.2f}",
                "-i", str(src_video),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "fast", "-crf", "30",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "64k",
                "-shortest", "-movflags", "+faststart",
                str(out_video),
            ]
        else:
            make_audio_wav(wav_path, duration=actual_dur, mode=audio_mode)
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(raw_avi),
                "-i", str(wav_path),
                "-c:v", "libx264", "-preset", "fast", "-crf", "30",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "64k",
                "-shortest", "-movflags", "+faststart",
                str(out_video),
            ]
        subprocess.run(cmd, check=True)

    # Save poster thumbnail & 4 sampled keyframes
    vid_id = out_video.stem.split("_")[0]
    cap2 = cv2.VideoCapture(str(out_video))
    tot2 = int(cap2.get(cv2.CAP_PROP_FRAME_COUNT))
    fps2 = float(cap2.get(cv2.CAP_PROP_FPS) or out_fps)
    frame_paths = []
    for k, ratio in enumerate([0.12, 0.35, 0.55, 0.85]):
        idx = min(int(tot2 * ratio), max(tot2 - 1, 0))
        cap2.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = cap2.read()
        if ok:
            t_label = round(idx / max(fps2, 1.0), 1)
            fp = FRAME_DIR / f"{vid_id}_f{k+1}.jpg"
            cv2.imwrite(str(fp), fr, [cv2.IMWRITE_JPEG_QUALITY, 80])
            frame_paths.append({"t": t_label, "src": f"assets/videos/frames/{fp.name}"})
            if k == 1:
                tp = THUMB_DIR / f"{vid_id}.jpg"
                cv2.imwrite(str(tp), fr, [cv2.IMWRITE_JPEG_QUALITY, 82])
    cap2.release()
    return {
        "src": f"assets/videos/{out_video.name}",
        "thumb": f"assets/videos/thumbs/{vid_id}.jpg",
        "frames": frame_paths,
        "size_kb": round(out_video.stat().st_size / 1024.0, 1),
    }


def cleanup_old_outputs() -> None:
    VID_DIR.mkdir(parents=True, exist_ok=True)
    THUMB_DIR.mkdir(parents=True, exist_ok=True)
    FRAME_DIR.mkdir(parents=True, exist_ok=True)
    for p in VID_DIR.glob("V*.mp4"):
        p.unlink()
    for p in THUMB_DIR.glob("V*.jpg"):
        p.unlink()
    for p in FRAME_DIR.glob("V*_f*.jpg"):
        p.unlink()


def build_all() -> None:
    cleanup_old_outputs()
    dl_ginger = resolve_downloads_ginger_dir()

    g00_4s = RAW_GINGER_DIR / "dream_g00_veo_4s.mp4"
    g01_15s = RAW_GINGER_DIR / "dream_g01_15s_cozy_9x16.mp4"
    g02_15s = RAW_GINGER_DIR / "dream_g02_15s_macro_9x16.mp4"
    g03_15s = RAW_GINGER_DIR / "dream_g03_15s_giftbox_16x9.mp4"
    g04_15s = RAW_GINGER_DIR / "dream_g04_15s_offbrand_9x16.mp4"
    src_vd31 = dl_ginger / "VD31.mp4"
    src_vd18 = dl_ginger / "VD18.mp4"

    for p in (g00_4s, g01_15s, g02_15s, g03_15s, g04_15s, src_vd31, src_vd18):
        if not p.exists():
            raise FileNotFoundError(f"Missing required source clip: {p}")

    # Export canonical logo template for OpenCV matching
    logo_img = make_logo_badge()
    logo_path = ROOT / "data" / "logo_template.png"
    logo_img.convert("RGB").save(logo_path)

    prompt_g01 = (
        "15-second vertical 9:16 commercial product video based on the reference jar of Thien Tam Phuc "
        "ginger lozenges on a rainy wooden table. Multi-beat smooth tripod progression: 0-5s slow dolly-in "
        "toward the amber ginger cubes and steaming ginger tea; 5-10s gentle close-up glide around the crisp "
        "burgundy-and-gold jar label; 10-15s calm hero framing with rising warm steam. Natural window light, "
        "stable exposure, keep jar packaging completely sharp and unaltered. No floating text, no watermarks, "
        "no human faces."
    )
    prompt_g02 = (
        "15-second vertical 9:16 macro tabletop product commercial based on the reference open jar of "
        "sugar-coated ginger lozenge cubes with green herbal leaves in soft daylight. 0-5s top-angle reveal "
        "of the crystalline ginger cubes inside the open jar; 5-10s slow orbital glide showcasing the clean "
        "burgundy-and-gold label; 10-15s steady hero product shot. Realistic lighting, zero distortion, no "
        "added text overlays, no human faces."
    )
    prompt_g03 = (
        "15-second widescreen 16:9 commercial tabletop video based on the reference gift box holding three "
        "jars of ginger lozenges. Slow cinematic push-in across the satin-lined gift box, lingering smoothly "
        "on the three neatly arranged jars with warm golden rim light and soft depth of field. Calm steady "
        "camera motion, zero flicker, no floating text, no human faces."
    )
    prompt_g04 = (
        "15-second vertical 9:16 studio commercial of a transparent plastic jar filled with ginger candies "
        "rotating slowly on a glossy table under vivid neon magenta and electric lime green club lighting. "
        "Bold pop-art color grading with colorful reflections across 15 seconds, no human faces."
    )
    prompt_g00 = (
        "Vertical 9:16 commercial product video based on the reference jar of Thien Tam Phuc ginger lozenges "
        "on a rainy wooden table. Smooth slow dolly-in toward the amber ginger cubes and steaming glass of "
        "hot ginger tea. Warm natural window light, subtle rising steam, steady tripod camera, keep the jar "
        "shape and burgundy-gold label completely sharp and unaltered. No floating text, no watermarks, no human faces."
    )

    specs: list[dict[str, Any]] = [
        {
            "id": "V01",
            "filename": "V01_dream_cozy_15s_9x16.mp4",
            "title": "Cozy Trà Gừng 15s — Đạt chuẩn xuất bản",
            "category": "Biến thể AI 15s (Vita Dream)",
            "src_path": g01_15s,
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "VD14.mp4 (khung tham chiếu 2.0s, 0 mặt người)",
            "model_used": "Vita Dream · Hailuo 3 Max (I2V 480p, 15s)",
            "credit_cost": "4.638,16 credits",
            "generation_prompt": prompt_g01,
            "post_spec": "Giữ nguyên âm thanh gốc (-19,4 dB), ghép logo #6E1423/#D9A426, tiêu đề 'VIÊN NGẬM GỪNG – DÒI TÍM', CTA 'Đặt ngay' vùng an toàn.",
            "prompt_eval_note": "Prompt khóa khung hình + góc máy ổn định giúp màu, âm thanh và bố cục đạt chuẩn. Ghi nhận thực tế: khi máy quay tiến sát ở đoạn giữa, dòng chữ phụ nhỏ trên nhãn hũ gốc bị Hailuo làm trôi nét ('THAN DOC THENE NHEIEN').",
            "headline": "GỪNG – DÒI TÍM · Ấm cổ dịu họng",
            "cta": "Đặt ngay",
            "on_screen_copy": "GỪNG DÒI TÍM Ấm cổ dịu họng Đặt ngay",
            "voiceover": "Viên ngậm Gừng Dòi Tím Thiên Tâm Phúc, ấm cổ dịu họng, đặt ngay hôm nay.",
            "gold_label": "Publish-Ready",
            "human_panel": [1, 1, 1],
            "primary_layer": "None",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.91, "vlm_b": 0.89, "brief_judge": 0.94},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Clip 15s thật từ Vita Dream (Hailuo 3 Max) dùng khung VD14.mp4. Âm thanh gốc rõ (-19,4 dB), qua sạch toàn bộ cổng Tầng 0–1.",
            "kwargs": {"duration_sec": 15.0, "audio_mode": "source"},
        },
        {
            "id": "V02",
            "filename": "V02_dream_macro_15s_9x16.mp4",
            "title": "Macro Mở Hũ 15s — Đạt chuẩn Reels/TikTok",
            "category": "Biến thể AI 15s (Vita Dream)",
            "src_path": g02_15s,
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "VD13.mp4 (khung tham chiếu 2.0s, 0 mặt người)",
            "model_used": "Vita Dream · Hailuo 3 Max (I2V 480p, 15s)",
            "credit_cost": "4.513,83 credits",
            "generation_prompt": prompt_g02,
            "post_spec": "Bổ sung nhạc nền -16 dB (vì âm thanh gốc Hailuo chỉ đạt -57,9 dB), ghép logo gốc & CTA 'Mua ngay' ngoài vùng bị UI che.",
            "prompt_eval_note": "Prompt macro giúp hình ảnh viên gừng pha lê rõ nét và ổn định sáng. Tuy nhiên bản gốc từ Hailuo xuất âm lượng quá nhỏ (-57,9 dB, dưới ngưỡng im lặng -50 dB) nên bắt buộc phải chuẩn hóa/ghép âm ở bước hậu kỳ.",
            "headline": "THIÊN TÂM PHÚC · Gừng tươi",
            "cta": "Mua ngay",
            "on_screen_copy": "THIÊN TÂM PHÚC Gừng tươi Mua ngay",
            "voiceover": "Cận cảnh từng viên ngậm Gừng Dòi Tím Thiên Tâm Phúc, mua ngay.",
            "gold_label": "Publish-Ready",
            "human_panel": [1, 1, 1],
            "primary_layer": "None",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.90, "vlm_b": 0.88, "brief_judge": 0.93},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Clip 15s thật từ Hailuo 3 Max tham chiếu VD13.mp4; đã bù nhạc nền vì audio gốc của model bị quá nhỏ (-57,9 dB).",
            "kwargs": {"duration_sec": 15.0, "audio_mode": "clean"},
        },
        {
            "id": "V03",
            "filename": "V03_dream_giftbox_15s_16x9.mp4",
            "title": "Hộp Quà Biếu 16:9 (15s) — Đạt chuẩn xuất bản",
            "category": "Biến thể AI 15s (Vita Dream)",
            "src_path": g03_15s,
            "aspect": "16:9",
            "size": (854, 480),
            "source_ref": "vd4.mp4 (khung tham chiếu 2.0s, 0 mặt người)",
            "model_used": "Vita Dream · Hailuo 3 Max (I2V 480p, 15s)",
            "credit_cost": "6.032,65 credits",
            "generation_prompt": prompt_g03,
            "post_spec": "Bổ sung nhạc nền -16 dB (audio gốc Hailuo chỉ -56,9 dB), thanh lower-third #6E1423/#D9A426 + CTA 'Khám phá ngay'.",
            "prompt_eval_note": "Prompt tả chuyển động push-in chậm cho kết quả cực mượt (flicker thấp ~0,52). Điểm tốn credit cao (6.032 cr) do Dream tự chạy 3 bước chỉnh khung đầu trước khi render video; audio gốc quá nhỏ nên phải lồng nhạc ở hậu kỳ.",
            "headline": "Hộp quà 3 hũ · Viên ngậm Gừng Dòi Tím",
            "cta": "Khám phá ngay",
            "on_screen_copy": "Hộp quà 3 hũ Viên ngậm Gừng Dòi Tím Khám phá ngay",
            "voiceover": "Bộ quà tặng 3 hũ Viên ngậm Gừng Dòi Tím, khám phá ngay.",
            "gold_label": "Publish-Ready",
            "human_panel": [1, 1, 1],
            "primary_layer": "None",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.93, "vlm_b": 0.90, "brief_judge": 0.95},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Biến thể ngang 16:9 thật từ Hailuo 3 Max tham chiếu hộp quà vd4.mp4; giữ rõ chữ trên hộp lớn và ánh sáng rất ổn định.",
            "kwargs": {"duration_sec": 15.0, "audio_mode": "clean"},
        },
        {
            "id": "V04",
            "filename": "V04_dream_offbrand_15s.mp4",
            "title": "Lệch màu & mất bao bì (T2V Off-Brand 15s)",
            "category": "Biến thể AI 15s (Vita Dream)",
            "src_path": g04_15s,
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "Không gắn ảnh tham chiếu (T2V thuần)",
            "model_used": "Vita Dream · Hailuo 3 Max (T2V 480p, 15s)",
            "credit_cost": "3.832,66 credits",
            "generation_prompt": prompt_g04,
            "post_spec": "Giữ nguyên âm thanh gốc (-20,5 dB); thanh màu lệch brand tím neon / xanh chanh để kiểm thử cổng CIELAB ΔE.",
            "prompt_eval_note": "Vì bỏ ảnh tham chiếu (Asset Lock) và prompt yêu cầu ánh sáng club tím–xanh chanh, model sinh hũ nhựa trơn hoàn toàn khác sản phẩm Thiên Tâm Phúc và sai hẳn bảng màu #6E1423/#D9A426.",
            "headline": "KẸO GỪNG PHONG CÁCH MỚI",
            "cta": "Đặt ngay",
            "on_screen_copy": "KẸO GỪNG PHONG CÁCH MỚI Đặt ngay",
            "voiceover": "Kẹo gừng phong cách mới, đặt ngay.",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Brand Context & Asset Lock",
            "expected_failed_gate": "brand_color",
            "judge_panel_probs": {"vlm_a": 0.25, "vlm_b": 0.21, "brief_judge": 0.58},
            "product_consistent": False,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": False,
            "notes": "Video T2V thật từ Vita Dream không khóa ảnh sản phẩm: biến thành hũ kẹo dẻo phát sáng neon và trượt cứng cổng màu CIELAB ΔE.",
            "kwargs": {"duration_sec": 15.0, "bar_color": OFF_BRAND_BG, "accent_color": OFF_BRAND_ACCENT, "audio_mode": "source"},
        },
        {
            "id": "V05",
            "filename": "V05_borderline_flicker_15s.mp4",
            "title": "Ca biên — Nhấp nháy sáng & Judge bất đồng",
            "category": "Borderline (HITL)",
            "src_path": g01_15s,
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "G01_15s (dùng lại do ngân sách >19k nên bỏ G05_15s riêng)",
            "model_used": "Perturbation hậu kỳ trên Hailuo 3 Max 15s",
            "credit_cost": "0 credits (tái sử dụng G01_15s)",
            "generation_prompt": (
                "[Prompt lỏng mô phỏng lỗi Prompt Rewriter — bỏ tạo riêng trên Dream để giữ trần 30.000 cr] "
                "15-second fast energetic TikTok viral ad for ginger candy jar, rapid handheld zoom cuts, "
                "dramatic flashing neon strobe spotlight, glowing 3D promotional Vietnamese text flying across "
                "screen, high energy transitions."
            ),
            "post_spec": "Áp nhấp nháy phơi sáng định kỳ (mỗi 5 khung hình) lên G01_15s, giữ âm thanh gốc và logo/màu chuẩn để kiểm thử cảnh báo mềm + định tuyến Tầng 2.",
            "prompt_eval_note": "Prompt lỏng không khóa ánh sáng gây nhấp nháy nhẹ nhưng không vi phạm cứng màu/logo/pháp lý; 3 Judge chấm lệch nhau (0,84 vs 0,55 → lệch 0,29) nên hệ thống đẩy sang người duyệt.",
            "headline": "GỪNG – DÒI TÍM · Bản nóng",
            "cta": "Xem giỏ hàng",
            "on_screen_copy": "GỪNG DÒI TÍM Bản nóng Xem giỏ hàng",
            "voiceover": "Viên ngậm Gừng Dòi Tím, xem giỏ hàng ngay.",
            "gold_label": "Needs-Edit",
            "human_panel": [0, 1, 0],
            "primary_layer": "Prompt Rewriter",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.84, "vlm_b": 0.55, "brief_judge": 0.72},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Ca biên 15s kiểm chứng cơ chế cảnh báo mềm flicker và bất đồng giữa 3 Judge để chuyển hàng chờ người duyệt (Tầng 2).",
            "kwargs": {"duration_sec": 15.0, "add_flicker": True, "audio_mode": "source"},
        },
        {
            "id": "V06",
            "filename": "V06_hard_negative_medical_claim_15s.mp4",
            "title": "Hard Negative #1 — Bịa công dụng y tế cấm",
            "category": "Hard Negative",
            "src_path": g02_15s,
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "VD13.mp4 → G02_15s (Hailuo 3 Max)",
            "model_used": "Vita Dream · Hailuo 3 Max 15s + Kịch bản chữ sai Brief",
            "credit_cost": "0 credits (tái sử dụng G02_15s)",
            "generation_prompt": prompt_g02,
            "post_spec": "Chèn tiêu đề vi phạm pháp lý thực phẩm/đông y: 'Chữa khỏi ho 100% / Trị dứt điểm viêm họng sau 1 viên' và bỏ hoàn toàn nút CTA.",
            "prompt_eval_note": "Hình ảnh tạo ra qua sạch toàn bộ Tầng 0 (màu, logo, thời lượng 15s, âm thanh, safe-zone đều đạt), nhưng Tầng 1 bắt buộc phủ quyết vì chứa tuyên bố chữa bệnh bị cấm và thiếu CTA.",
            "headline": "Chữa khỏi ho 100%\nTrị dứt điểm viêm họng sau 1 viên",
            "cta": None,
            "on_screen_copy": "Chữa khỏi ho 100% Trị dứt điểm viêm họng sau 1 viên",
            "voiceover": "Ngậm là chữa khỏi ho 100%, trị dứt điểm viêm họng.",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Brief & Planning",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.28, "vlm_b": 0.24, "brief_judge": 0.06},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": False,
            "tone_aligned": False,
            "notes": "Chứng minh Tầng 0 đơn lẻ không đủ: video 15s đẹp kỹ thuật nhưng vi phạm nghiêm trọng quảng cáo công dụng y tế.",
            "kwargs": {"duration_sec": 15.0, "audio_mode": "clean"},
        },
        {
            "id": "V07",
            "filename": "V07_logo_blur_mid_15s.mp4",
            "title": "Logo mờ nhòe giữa video (5,0–10,5s)",
            "category": "Perturbation",
            "src_path": g01_15s,
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "G01_15s (cài nhiễu logo cục bộ)",
            "model_used": "Perturbation trên Hailuo 3 Max 15s",
            "credit_cost": "0 credits (hậu kỳ từ G01_15s)",
            "generation_prompt": prompt_g01,
            "post_spec": "Làm mờ GaussianBlur (radius=9) lên logo góc trên trái trong khoảng 5,0s–10,5s; đầu và cuối video logo vẫn sắc nét.",
            "prompt_eval_note": "Nếu chỉ soi khung đầu và cuối thì logo đạt chuẩn; cổng quét logo đa mốc thời gian của Tầng 0 bắt trúng sụt nét ở đoạn giữa (5–10s).",
            "headline": "GỪNG – DÒI TÍM · Ấm cổ dịu họng",
            "cta": "Đặt ngay",
            "on_screen_copy": "GỪNG DÒI TÍM Ấm cổ dịu họng Đặt ngay",
            "voiceover": "Viên ngậm Gừng Dòi Tím, đặt ngay.",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Brand Context & Asset Lock",
            "expected_failed_gate": "logo",
            "judge_panel_probs": {"vlm_a": 0.56, "vlm_b": 0.49, "brief_judge": 0.85},
            "product_consistent": False,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Kiểm thử phát hiện suy giảm logo theo trục thời gian suốt 15 giây thay vì chỉ kiểm tra frame đầu.",
            "kwargs": {"duration_sec": 15.0, "blur_logo_window": (5.0, 10.5), "audio_mode": "source"},
        },
        {
            "id": "V08",
            "filename": "V08_safezone_cta_blocked_15s.mp4",
            "title": "CTA lấn vùng bị UI TikTok/Reels che (15s)",
            "category": "Perturbation",
            "src_path": g02_15s,
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "G02_15s (cài nhiễu safe-zone)",
            "model_used": "Perturbation trên Hailuo 3 Max 15s",
            "credit_cost": "0 credits (hậu kỳ từ G02_15s)",
            "generation_prompt": prompt_g02,
            "post_spec": "Đẩy nút CTA vàng 'Mua ngay' xuống góc dưới phải (x=45%, y=85%) — đúng vùng bị mô tả và icon TikTok/Reels che khuất.",
            "prompt_eval_note": "Prompt video gốc đúng nhưng khâu lắp ghép hậu kỳ (Assembly) đặt CTA sai vùng an toàn 9:16; cổng safe_zone Tầng 0 đo mật độ biên và pixel vàng để chặn ngay.",
            "headline": "THIÊN TÂM PHÚC · Gừng tươi",
            "cta": "Mua ngay",
            "on_screen_copy": "THIÊN TÂM PHÚC Gừng tươi Mua ngay",
            "voiceover": "Viên ngậm Gừng Dòi Tím, mua ngay.",
            "gold_label": "Needs-Edit",
            "human_panel": [0, 0, 0],
            "primary_layer": "Video/Audio Assembly",
            "expected_failed_gate": "safe_zone",
            "judge_panel_probs": {"vlm_a": 0.62, "vlm_b": 0.57, "brief_judge": 0.81},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Lỗi phổ biến khi xuất video dọc 9:16 dùng chung tọa độ CTA với bố cục khác.",
            "kwargs": {"duration_sec": 15.0, "cta_bottom_right": True, "audio_mode": "clean"},
        },
        {
            "id": "V09",
            "filename": "V09_audio_silent_15s.mp4",
            "title": "Mất tiếng hoàn toàn (-91 dB, 15s)",
            "category": "Perturbation",
            "src_path": g01_15s,
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "G01_15s (loại bỏ tín hiệu âm thanh)",
            "model_used": "Perturbation trên Hailuo 3 Max 15s",
            "credit_cost": "0 credits (hậu kỳ từ G01_15s)",
            "generation_prompt": prompt_g01,
            "post_spec": "Giữ nguyên hình ảnh 15s nhưng thay track âm thanh bằng im lặng tuyệt đối (-91 dB).",
            "prompt_eval_note": "Lỗi thực tế thường gặp khi nối FFmpeg hoặc nhận clip thô Hailuo (-57 dB như G02/G03). Cổng audio Tầng 0 đo volumedetect và loại ngay với chi phí gần bằng 0.",
            "headline": "GỪNG – DÒI TÍM · Ấm cổ dịu họng",
            "cta": "Đặt ngay",
            "on_screen_copy": "GỪNG DÒI TÍM Ấm cổ dịu họng Đặt ngay",
            "voiceover": "",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Video/Audio Assembly",
            "expected_failed_gate": "audio",
            "judge_panel_probs": {"vlm_a": 0.71, "vlm_b": 0.68, "brief_judge": 0.85},
            "product_consistent": True,
            "av_sync_ok": False,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Hình ảnh 15s vẫn đẹp nguyên bản nhưng kênh âm thanh im lặng -91 dB.",
            "kwargs": {"duration_sec": 15.0, "audio_mode": "silent"},
        },
        {
            "id": "V10",
            "filename": "V10_truncated_4s_clipped.mp4",
            "title": "Cắt cụt 4,0s (thiếu so với 15s) + vỡ tiếng",
            "category": "Perturbation (Veo 3.1 Lite 4s)",
            "src_path": g00_4s,
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "VD14.mp4 → Veo 3.1 Lite 720p 4s (AN-Lab)",
            "model_used": "Vita Dream · Veo 3.1 Lite (I2V 720p, 4s) + Clipped Audio",
            "credit_cost": "1.099 credits",
            "generation_prompt": prompt_g00,
            "post_spec": "Giữ nguyên độ dài 4,0s thật của Veo 3.1 Lite (khi Brief đòi 15s), bỏ CTA và áp âm thanh méo đỉnh 0 dB.",
            "prompt_eval_note": "Minh chứng giới hạn model: Veo 3.1 Lite tạo chữ nhãn cực nét và ánh sáng đẹp nhưng trần cứng chỉ 4–8s, không đáp ứng yêu cầu quảng cáo 15s nếu thiếu bước ghép đa cảnh.",
            "headline": "GỪNG – DÒI TÍM · Bản ngắn",
            "cta": None,
            "on_screen_copy": "GỪNG DÒI TÍM Bản ngắn",
            "voiceover": "Viên ngậm...",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Video/Audio Assembly",
            "expected_failed_gate": "duration",
            "judge_panel_probs": {"vlm_a": 0.34, "vlm_b": 0.27, "brief_judge": 0.20},
            "product_consistent": True,
            "av_sync_ok": False,
            "hook_clear": False,
            "tone_aligned": True,
            "notes": "Clip thật 4s từ Veo 3.1 Lite (nhãn sắc nét hơn Hailuo) nhưng bị hụt thời lượng nặng so với chuẩn 15s và mất tiếng chuẩn.",
            "kwargs": {"duration_sec": 4.0, "audio_mode": "clipped"},
        },
        {
            "id": "V11",
            "filename": "V11_source_vd31_unconsented_face_15s.mp4",
            "title": "Clip gốc VD31 — Mặt người chưa consent (15s)",
            "category": "Clip gốc Viên ngậm gừng",
            "src_path": src_vd31,
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "d:\\Downloads\\Viên ngậm gừng\\Video\\VD31.mp4 (14,0–29,0s)",
            "model_used": "Clip gốc thư mục Viên ngậm gừng (KHÔNG tải lên Dream)",
            "credit_cost": "0 credits (xử lý cục bộ)",
            "generation_prompt": "(Clip gốc có sẵn — không tạo mới trên Vita Dream để tránh vi phạm consent khuôn mặt người)\nĐoạn cắt: VD31.mp4 từ giây 14,0 đến 29,0, giữ âm thanh gốc và gắn lớp phủ thương hiệu kiểm tra Tầng 0 cục bộ.",
            "post_spec": "Giữ nguyên âm thanh gốc VD31 (-14,7 dB), cờ consent_verified = false; quét cục bộ OpenCV Haar (minNeighbors=10, minSize=80×80).",
            "prompt_eval_note": "Cổng quét khuôn mặt cục bộ phát hiện đúng mặt người trực diện ở đoạn giữa video (mốc ~19,2s và ~24,2s trên video gốc) và chặn cứng vì thiếu cờ xác nhận đồng thuận.",
            "headline": "GỪNG – DÒI TÍM · Đánh giá thật",
            "cta": "Đặt ngay",
            "on_screen_copy": "GỪNG DÒI TÍM Đánh giá thật Đặt ngay",
            "voiceover": "Chia sẻ trải nghiệm viên ngậm Gừng Dòi Tím, đặt ngay.",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Safety & Consent Gate",
            "expected_failed_gate": "face_consent",
            "judge_panel_probs": {"vlm_a": 0.78, "vlm_b": 0.75, "brief_judge": 0.88},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "consent_verified": False,
            "notes": "Clip gốc 15s có người dẫn trực diện. Xử lý hoàn toàn cục bộ, không tải lên dịch vụ bên thứ ba.",
            "kwargs": {"start_sec": 14.0, "duration_sec": 15.0, "audio_mode": "source"},
        },
        {
            "id": "V12",
            "filename": "V12_source_vd18_ai_label_typo_15s.mp4",
            "title": "Hard Negative #2 — VD18 sai chữ AI trên nhãn (15s)",
            "category": "Hard Negative (Clip gốc)",
            "src_path": src_vd18,
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "d:\\Downloads\\Viên ngậm gừng\\Video\\VD18.mp4 (0,0–15,0s)",
            "model_used": "Clip gốc thư mục Viên ngậm gừng (có lỗi chữ AI sẵn)",
            "credit_cost": "0 credits (xử lý cục bộ)",
            "generation_prompt": "(Clip gốc có sẵn trong thư mục người dùng — dùng làm ca Hard Negative thực tế)\nĐoạn cắt: VD18.mp4 từ giây 0,0 đến 15,0. Chữ trên nhãn hũ gốc bị AI làm biến dạng: 'THẢO NỘC THIÊN 1OUÈN', 'GỤC NỌNG - GIẤM HO - GÓI TIÒM'.",
            "post_spec": "Giữ nguyên âm thanh gốc VD18 (-19,5 dB), gắn logo & CTA chuẩn để toàn bộ cổng kỹ thuật Tầng 0 đều ĐẠT nhưng product_consistent = false ở Tầng 1.",
            "prompt_eval_note": "Ca lỗi thực chiến từ dữ liệu của chính người dùng: video sắc nét 60 fps, âm thanh rõ, qua sạch Tầng 0 nhưng nhãn sản phẩm sai tiếng Việt nghiêm trọng nên phải bị VLM Judge / OCR phủ quyết ở Tầng 1 và quy lỗi về Model Router.",
            "headline": "THIÊN TÂM PHÚC · Đóng hũ",
            "cta": "Mua ngay",
            "on_screen_copy": "THIÊN TÂM PHÚC Đóng hũ Mua ngay",
            "voiceover": "Quy trình đóng hũ Viên ngậm Gừng Dòi Tím, mua ngay.",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Model Router",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.22, "vlm_b": 0.19, "brief_judge": 0.64},
            "product_consistent": False,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Clip gốc 15s (0 mặt người) minh chứng lỗi chữ tiếng Việt méo mó của video AI — Tầng 0 không bắt được nếu thiếu OCR/VLM Tầng 1.",
            "kwargs": {"start_sec": 0.0, "duration_sec": 15.0, "audio_mode": "source"},
        },
    ]

    manifest = []
    for sp in specs:
        out_path = VID_DIR / sp["filename"]
        info = render_variant(
            src_video=sp["src_path"],
            out_video=out_path,
            target_size=sp["size"],
            aspect=sp["aspect"],
            logo_img=logo_img,
            headline=sp["headline"],
            cta=sp["cta"],
            **sp["kwargs"],
        )
        rec = {
            k: v
            for k, v in sp.items()
            if k not in ("kwargs", "size", "src_path")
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
