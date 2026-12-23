"""Build the honest 15-video Thiên Tâm Phúc Ginger Lozenge benchmark corpus (v2).

Key honesty & quality upgrades:
- All 4 Hailuo 3 Max clips that redrew the product jar/box (V04-V07) are honestly labeled Reject
  because Vietnamese packaging text drifted on 480p AI generation.
- Adds 2 genuine Publish-Ready Hybrid videos (V01, V02): text-free 15s AI B-roll (G05/G06) paired
  with locked authentic product packaging from VD13.mp4 (sharp Vietnamese diacritics).
- Keeps V03 (vd7.mp4 authentic source) as sharp-label baseline control.
- Moves clean 9:16 CTA button to bottom-left safe area so it never obscures the product label.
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
    draw.polygon([(12, 30), (20, 12), (28, 18), (22, 34)], fill=(*accent, 255))
    draw.line([(16, 33), (24, 17)], fill=(*bg, 248), width=2)
    draw.text((35, h // 2 - 7), "THIÊN TÂM PHÚC", fill=(255, 255, 255, 255), font=load_font(12, True), anchor="lm")
    draw.text((35, h // 2 + 10), "GỪNG · DÒI TÍM", fill=(*accent, 255), font=load_font(10, True), anchor="lm")
    return img


def make_packshot_card(img_path: Path, card_size: tuple[int, int] = (232, 316)) -> Image.Image:
    """Create a sharp composited authentic product packshot card for 16:9 hybrid video."""
    cw, ch = card_size
    src = Image.open(img_path).convert("RGB")
    sw, sh = src.size
    # Crop centered jar area slightly tighter so packaging text is maximally crisp
    crop_top = int(sh * 0.22)
    crop_bot = int(sh * 0.86)
    src = src.crop((0, crop_top, sw, crop_bot))
    # Resize preserving aspect to fit neatly inside card inner area
    inner_w, inner_h = cw - 12, ch - 12
    src.thumbnail((inner_w, inner_h), Image.Resampling.LANCZOS)
    card = Image.new("RGBA", (src.width + 12, src.height + 12), (0, 0, 0, 0))
    draw = ImageDraw.Draw(card)
    draw.rounded_rectangle(
        [(0, 0), (card.width - 1, card.height - 1)],
        radius=12,
        fill=(255, 255, 255, 248),
        outline=(*ACCENT_GOLD, 255),
        width=3,
    )
    # Round-mask corners cleanly
    mask = Image.new("L", src.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([(0, 0), (src.width - 1, src.height - 1)], radius=8, fill=255)
    card.paste(src, (6, 6), mask)
    return card


def make_audio_wav(path: Path, duration: float = 15.0, mode: str = "clean", sr: int = 44100) -> None:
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
    packshot_card: Image.Image | None = None,
) -> np.ndarray:
    h, w = frame_bgr.shape[:2]
    rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    canvas = Image.fromarray(rgb).convert("RGBA")
    draw = ImageDraw.Draw(canvas)

    # Paste locked authentic product packshot card on 16:9 hybrid (above lower-third bar)
    if packshot_card is not None and aspect == "16:9":
        px = w - packshot_card.width - int(w * 0.055)
        py = int(h * 0.06)
        canvas.alpha_composite(packshot_card, (px, py))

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
                # Deliberate safe-zone violation (TikTok/Reels bottom-right UI area)
                cw, ch = 192, 54
                cx0, cy0 = int(w * 0.45), int(h * 0.85)
                draw.rounded_rectangle([(cx0, cy0), (cx0 + cw, cy0 + ch)], radius=10, fill=(*accent_color, 255), outline=(255, 255, 255, 255), width=2)
                draw.text((cx0 + cw // 2, cy0 + ch // 2), cta, fill=(*bar_color, 255), font=load_font(18, True), anchor="mm")
            else:
                # Clean safe placement: bottom-left below jar label, clear of bottom-right UI
                cw, ch = 166, 40
                cx0, cy0 = int(w * 0.05), int(h * 0.72)
                draw.rounded_rectangle([(cx0, cy0), (cx0 + cw, cy0 + ch)], radius=9, fill=(*accent_color, 255))
                draw.text((cx0 + cw // 2, cy0 + ch // 2), cta, fill=(*bar_color, 255), font=load_font(16, True), anchor="mm")

    return cv2.cvtColor(np.array(canvas.convert("RGB")), cv2.COLOR_RGB2BGR)


def _iter_segment_frames(src_path: Path, start_sec: float, dur_sec: float, out_fps: float, target_size: tuple[int, int]):
    tw, th = target_size
    cap = cv2.VideoCapture(str(src_path))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
    total_src = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    start_idx = min(int(round(start_sec * fps)), max(total_src - 1, 0))
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_idx)
    cur_idx = start_idx
    last_frame = None
    n_frames = max(int(round(dur_sec * out_fps)), 1)
    for i in range(n_frames):
        target_idx = min(int(round((start_sec + i / out_fps) * fps)), max(total_src - 1, 0))
        while cur_idx <= target_idx:
            ok, fr = cap.read()
            if not ok:
                break
            last_frame = fr
            cur_idx += 1
        if last_frame is None:
            break
        yield cv2.resize(last_frame, (tw, th), interpolation=cv2.INTER_AREA)
    cap.release()


def render_variant(
    segments: list[tuple[Path, float, float]],
    out_video: Path,
    target_size: tuple[int, int],
    aspect: str,
    logo_img: Image.Image,
    headline: str,
    cta: str | None,
    bar_color: tuple[int, int, int] = PRIMARY_BURGUNDY,
    accent_color: tuple[int, int, int] = ACCENT_GOLD,
    blur_logo_window: tuple[float, float] | None = None,
    cta_bottom_right: bool = False,
    audio_mode: str = "clean",
    audio_src: tuple[Path, float, float] | None = None,
    add_flicker: bool = False,
    packshot_card: Image.Image | None = None,
) -> dict[str, Any]:
    tw, th = target_size
    out_fps = 16.0
    total_dur = sum(d for _p, _s, d in segments)

    with tempfile.TemporaryDirectory(prefix="ginger_v2_") as tmp:
        tmp_dir = Path(tmp)
        raw_avi = tmp_dir / "frames.mp4"
        wav_path = tmp_dir / "audio.wav"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(raw_avi), fourcc, out_fps, (tw, th))

        frame_idx = 0
        for seg_path, seg_start, seg_dur in segments:
            for frame in _iter_segment_frames(seg_path, seg_start, seg_dur, out_fps, (tw, th)):
                t_sec = frame_idx / out_fps
                if add_flicker and (frame_idx % 5 == 0):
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
                    packshot_card=packshot_card,
                )
                writer.write(branded)
                frame_idx += 1
        writer.release()

        if audio_mode == "source" and audio_src is not None:
            a_path, a_start, a_dur = audio_src
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(raw_avi),
                "-ss", f"{a_start:.2f}", "-t", f"{a_dur:.2f}",
                "-i", str(a_path),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "libx264", "-preset", "fast", "-crf", "31",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "64k",
                "-shortest", "-movflags", "+faststart",
                str(out_video),
            ]
        else:
            make_audio_wav(wav_path, duration=total_dur, mode=audio_mode)
            cmd = [
                FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(raw_avi),
                "-i", str(wav_path),
                "-c:v", "libx264", "-preset", "fast", "-crf", "31",
                "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "64k",
                "-shortest", "-movflags", "+faststart",
                str(out_video),
            ]
        subprocess.run(cmd, check=True)

    vid_id = out_video.stem.split("_")[0]
    cap2 = cv2.VideoCapture(str(out_video))
    tot2 = int(cap2.get(cv2.CAP_PROP_FRAME_COUNT))
    fps2 = float(cap2.get(cv2.CAP_PROP_FPS) or out_fps)
    frame_paths = []
    for k, ratio in enumerate([0.12, 0.35, 0.62, 0.85]):
        idx = min(int(tot2 * ratio), max(tot2 - 1, 0))
        cap2.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, fr = cap2.read()
        if ok:
            t_label = round(idx / max(fps2, 1.0), 1)
            fp = FRAME_DIR / f"{vid_id}_f{k+1}.jpg"
            cv2.imwrite(str(fp), fr, [cv2.IMWRITE_JPEG_QUALITY, 80])
            frame_paths.append({"t": t_label, "src": f"assets/videos/frames/{fp.name}"})
            if k == 2:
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
    g05_broll_9x16 = RAW_GINGER_DIR / "dream_g05_broll_15s_9x16.mp4"
    g06_broll_16x9 = RAW_GINGER_DIR / "dream_g06_broll_15s_16x9.mp4"
    ref_vd13 = RAW_GINGER_DIR / "ref_vd13_openjar.jpg"
    src_vd13 = dl_ginger / "VD13.mp4"
    src_vd7 = dl_ginger / "vd7.mp4"
    src_vd31 = dl_ginger / "VD31.mp4"
    src_vd18 = dl_ginger / "VD18.mp4"

    for p in (g00_4s, g01_15s, g02_15s, g03_15s, g04_15s, g05_broll_9x16, g06_broll_16x9, ref_vd13, src_vd13, src_vd7, src_vd31, src_vd18):
        if not p.exists():
            raise FileNotFoundError(f"Missing required source: {p}")

    logo_img = make_logo_badge()
    logo_img.convert("RGB").save(ROOT / "data" / "logo_template.png")

    # Crisp authentic packshot frame extracted at VD13.mp4 @ 8.5s (35% of 24.3s) where label is spotless
    cap_p = cv2.VideoCapture(str(src_vd13))
    fps_p = float(cap_p.get(cv2.CAP_PROP_FPS) or 30.0)
    cap_p.set(cv2.CAP_PROP_POS_FRAMES, int(8.5 * fps_p))
    ok_p, fr_p = cap_p.read()
    cap_p.release()
    assert ok_p
    packshot_tmp = RAW_GINGER_DIR / "vd13_packshot_sharp.jpg"
    cv2.imwrite(str(packshot_tmp), fr_p, [cv2.IMWRITE_JPEG_QUALITY, 95])
    packshot_card = make_packshot_card(packshot_tmp, card_size=(286, 344))

    prompt_broll_9x16 = (
        "15-second vertical 9:16 cinematic food B-roll of fresh sliced yellow ginger roots, a steaming glass "
        "cup of golden ginger tea with rising steam, dark green herbal leaves, and translucent amber sugar-coated "
        "ginger cubes resting on a small ceramic dish over a warm sunlit wooden table. Smooth slow tripod dolly-in, "
        "rich natural daylight, zero flicker. Strictly no jars, no packaging, no labels, no text, no watermarks, no human faces."
    )
    prompt_broll_16x9 = (
        "15-second widescreen 16:9 commercial herbal B-roll on a warm rustic wooden table: fresh ginger roots "
        "with golden slices, a clear glass teapot pouring hot amber ginger tea with gentle steam, and a wooden "
        "bowl of crystalline ginger lozenge cubes beside green leaves. Calm slow cinematic push-in, warm golden "
        "rim light, stable exposure. Strictly no jars, no packaging, no labels, no text, no watermarks, no human faces."
    )
    prompt_g01 = (
        "15-second vertical 9:16 commercial product video based on the reference jar of Thien Tam Phuc "
        "ginger lozenges on a rainy wooden table. Multi-beat smooth tripod progression: 0-5s slow dolly-in "
        "toward the amber ginger cubes and steaming ginger tea; 5-10s gentle close-up glide around the crisp "
        "burgundy-and-gold jar label; 10-15s calm hero framing with rising warm steam. Natural window light, "
        "stable exposure, keep jar packaging completely sharp and unaltered. No floating text, no watermarks, no human faces."
    )
    prompt_g02 = (
        "15-second vertical 9:16 macro tabletop product commercial based on the reference open jar of "
        "sugar-coated ginger lozenge cubes with green herbal leaves in soft daylight. 0-5s top-angle reveal "
        "of the crystalline ginger cubes inside the open jar; 5-10s slow orbital glide showcasing the clean "
        "burgundy-and-gold label; 10-15s steady hero product shot. Realistic lighting, zero distortion, no added text overlays, no human faces."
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

    # Note: in VD13.mp4 (0-7.5s) the jar label is razor sharp! Use 0.0-7.5s for V01 second half.
    specs: list[dict[str, Any]] = [
        {
            "id": "V01",
            "filename": "V01_hybrid_9x16_15s.mp4",
            "title": "Hybrid 9:16 (B-roll AI + Hũ thật nét chữ)",
            "category": "Publish-Ready (Hybrid Asset-Lock)",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "G05 B-roll AI (0–7,5s) + VD13.mp4 quay thật (7,5–15,0s)",
            "model_used": "Hybrid: Hailuo 3 Max B-roll (no text) + Packshot gốc VD13",
            "credit_cost": "3.838,25 credits",
            "generation_prompt": prompt_broll_9x16,
            "post_spec": "Ghép 2 cảnh: 0–7,5s B-roll trà gừng AI không chữ + 7,5–15s hũ thật VD13.mp4. Lồng nhạc nền -16 dB (vì B-roll gốc -91 dB). Dời nút CTA 'Đặt ngay' xuống góc dưới trái để không đè nhãn.",
            "prompt_eval_note": "Giải pháp sửa kiến trúc Agent: không bắt model AI vẽ lại nhãn chữ tiếng Việt nhỏ nữa. B-roll sạch chữ + cảnh hũ thật giúp Windows OCR đọc khớp từ khóa chuẩn, CTA không che nhãn.",
            "headline": "GỪNG – DÒI TÍM · Ấm cổ dịu họng",
            "cta": "Đặt ngay",
            "on_screen_copy": "GỪNG DÒI TÍM Ấm cổ dịu họng Đặt ngay",
            "voiceover": "Viên ngậm Gừng Dòi Tím Thiên Tâm Phúc, ấm cổ dịu họng, đặt ngay.",
            "gold_label": "Publish-Ready",
            "human_panel": [1, 1, 1],
            "primary_layer": "None",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.93, "vlm_b": 0.90, "brief_judge": 0.95},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Bản Hybrid 15s đầu tiên đạt xuất bản thật: nửa đầu B-roll AI không chữ, nửa sau hũ Thiên Tâm Phúc thật nét từng dấu tiếng Việt.",
            "kwargs": {
                "segments": [(g05_broll_9x16, 0.0, 7.5), (src_vd13, 0.0, 7.5)],
                "audio_mode": "clean",
            },
        },
        {
            "id": "V02",
            "filename": "V02_hybrid_16x9_15s.mp4",
            "title": "Hybrid 16:9 (B-roll rót trà AI + Packshot khóa cứng)",
            "category": "Publish-Ready (Hybrid Asset-Lock)",
            "aspect": "16:9",
            "size": (854, 480),
            "source_ref": "G06 B-roll AI 16:9 + Packshot hũ thật VD13.mp4 (@8,5s)",
            "model_used": "Hybrid: Hailuo 3 Max B-roll 16:9 + Khóa ảnh VD13",
            "credit_cost": "3.829,65 credits",
            "generation_prompt": prompt_broll_16x9,
            "post_spec": "Nền B-roll rót trà gừng AI 16:9 không chữ; khóa cứng thẻ ảnh hũ thật cắt từ VD13.mp4 ở góc phải trên thanh lower-third; lồng nhạc nền -16 dB + CTA 'Khám phá ngay'.",
            "prompt_eval_note": "Cách làm an toàn nhất cho video ngang 16:9: chuyển động rót trà rất mượt từ AI, còn toàn bộ bao bì & chữ tiếng Việt giữ nguyên ảnh chụp thật không bị biến dạng.",
            "headline": "THIÊN TÂM PHÚC · Viên ngậm Gừng Dòi Tím",
            "cta": "Khám phá ngay",
            "on_screen_copy": "THIÊN TÂM PHÚC Viên ngậm Gừng Dòi Tím Khám phá ngay",
            "voiceover": "Thưởng thức trà gừng ấm cùng Viên ngậm Gừng Dòi Tím, khám phá ngay.",
            "gold_label": "Publish-Ready",
            "human_panel": [1, 1, 1],
            "primary_layer": "None",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.94, "vlm_b": 0.91, "brief_judge": 0.96},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Video 16:9 Hybrid đạt chuẩn: B-roll AI không chữ kết hợp packshot thật khóa cứng bằng compositing.",
            "kwargs": {
                "segments": [(g06_broll_16x9, 0.0, 15.0)],
                "audio_mode": "clean",
                "packshot_card": packshot_card,
            },
        },
        {
            "id": "V03",
            "filename": "V03_source_vd7_clean_15s.mp4",
            "title": "Đối chứng clip gốc vd7.mp4 — Nhãn nét chữ (15s)",
            "category": "Publish-Ready (Đối chứng gốc)",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "d:\\Downloads\\Viên ngậm gừng\\Video\\vd7.mp4 (0–15s)",
            "model_used": "Clip gốc thư mục Viên ngậm gừng (chữ nhãn nét)",
            "credit_cost": "0 credits (xử lý cục bộ)",
            "generation_prompt": "(Clip gốc đối chứng chữ sắc nét từ thư mục người dùng — không tạo mới bằng AI)\nĐoạn cắt: vd7.mp4 từ 0,0s đến 15,0s (0 mặt người, chữ 'THIÊN TÂM PHÚC / GỪNG - DÒI TÍM' rõ nét).",
            "post_spec": "Giữ nguyên âm thanh gốc vd7 (-16,8 dB), ghép logo chuẩn + CTA 'Mua ngay' dời xuống góc dưới trái không che nhãn.",
            "prompt_eval_note": "Đóng vai trò mốc đối chứng dương (Positive Control) chứng minh Windows OCR cho qua sạch video thật có chữ bao bì rõ ràng.",
            "headline": "THIÊN TÂM PHÚC · Gừng Dòi Tím",
            "cta": "Mua ngay",
            "on_screen_copy": "THIÊN TÂM PHÚC Gừng Dòi Tím Mua ngay",
            "voiceover": "Viên ngậm Gừng Dòi Tím Thiên Tâm Phúc, mua ngay hôm nay.",
            "gold_label": "Publish-Ready",
            "human_panel": [1, 1, 1],
            "primary_layer": "None",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.92, "vlm_b": 0.89, "brief_judge": 0.93},
            "product_consistent": True,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Clip gốc sạch chữ 15s dùng làm đối chứng để hiệu chỉnh cổng Windows OCR không báo nhầm nhãn thật.",
            "kwargs": {
                "segments": [(src_vd7, 0.0, 15.0)],
                "audio_mode": "source",
                "audio_src": (src_vd7, 0.0, 15.0),
            },
        },
        {
            "id": "V04",
            "filename": "V04_hailuo_cozy_badtext_15s.mp4",
            "title": "Hailuo 3 Max Cozy — Lỗi chữ bao bì tiếng Việt",
            "category": "Reject thật (AI vẽ lại nhãn)",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "VD14.mp4 (khung tham chiếu 2.0s)",
            "model_used": "Vita Dream · Hailuo 3 Max (I2V 480p, 15s)",
            "credit_cost": "4.638,16 credits",
            "generation_prompt": prompt_g01,
            "post_spec": "Giữ nguyên video và âm thanh gốc Hailuo (-19,4 dB); dời CTA xuống góc dưới trái để lộ rõ toàn bộ lỗi chữ trên nhãn hũ.",
            "prompt_eval_note": "Dù prompt ghi rõ 'keep jar packaging completely sharp and unaltered', Hailuo 3 Max 480p vẫn làm méo chữ thành 'THAN DOC THENE NHEIEN', 'Viên Ngâm', 'DẦY EÒM'. Windows OCR bắt trúng và Tầng 1 phủ quyết.",
            "headline": "GỪNG – DÒI TÍM · Ấm cổ dịu họng",
            "cta": "Đặt ngay",
            "on_screen_copy": "GỪNG DÒI TÍM Ấm cổ dịu họng Đặt ngay",
            "voiceover": "Viên ngậm Gừng Dòi Tím Thiên Tâm Phúc, đặt ngay.",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Model Router",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.24, "vlm_b": 0.20, "brief_judge": 0.72},
            "product_consistent": False,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Đã hạ từ Auto-Approve (v1) xuống Reject trung thực (v2) sau khi người dùng chỉ ra và Windows OCR xác nhận lỗi chữ tiếng Việt trên bao bì.",
            "kwargs": {
                "segments": [(g01_15s, 0.0, 15.0)],
                "audio_mode": "source",
                "audio_src": (g01_15s, 0.0, 15.0),
            },
        },
        {
            "id": "V05",
            "filename": "V05_hailuo_macro_badtext_15s.mp4",
            "title": "Hailuo 3 Max Macro — Méo chữ 'THÈN TÂM PHÚC'",
            "category": "Reject thật (AI vẽ lại nhãn)",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "VD13.mp4 (khung tham chiếu 2.0s)",
            "model_used": "Vita Dream · Hailuo 3 Max (I2V 480p, 15s)",
            "credit_cost": "4.513,83 credits",
            "generation_prompt": prompt_g02,
            "post_spec": "Bù nhạc nền -16 dB (vì audio gốc Hailuo chỉ -57,9 dB); dời CTA xuống góc dưới trái để thấy rõ tên thương hiệu bị méo.",
            "prompt_eval_note": "Tên thương hiệu bị bóp thành 'THÈN TÂM PHÚC', cột chữ công dụng bên phải nát hoàn toàn và audio gốc quá nhỏ (-57,9 dB). Không được phép xuất bản.",
            "headline": "THIÊN TÂM PHÚC · Gừng tươi",
            "cta": "Mua ngay",
            "on_screen_copy": "THIÊN TÂM PHÚC Gừng tươi Mua ngay",
            "voiceover": "Viên ngậm Gừng Dòi Tím Thiên Tâm Phúc, mua ngay.",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Model Router",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.22, "vlm_b": 0.19, "brief_judge": 0.68},
            "product_consistent": False,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Đã sửa lại thành Reject trung thực: lỗi chữ tên thương hiệu + audio gốc dưới ngưỡng im lặng.",
            "kwargs": {
                "segments": [(g02_15s, 0.0, 15.0)],
                "audio_mode": "clean",
            },
        },
        {
            "id": "V06",
            "filename": "V06_hailuo_giftbox_badtext_15s.mp4",
            "title": "Hailuo 3 Max Hộp quà — Sai dấu & lệch brand",
            "category": "Reject thật (AI vẽ lại nhãn)",
            "aspect": "16:9",
            "size": (854, 480),
            "source_ref": "vd4.mp4 (khung tham chiếu 2.0s)",
            "model_used": "Vita Dream · Hailuo 3 Max (I2V 480p, 15s)",
            "credit_cost": "6.032,65 credits",
            "generation_prompt": prompt_g03,
            "post_spec": "Bù nhạc nền -16 dB (audio gốc Hailuo chỉ -56,9 dB); gắn thanh lower-third chuẩn Thiên Tâm Phúc.",
            "prompt_eval_note": "Lỗi kép: (1) sai dấu trên nắp hộp ('Đối Tím' thay vì 'Dòi Tím'), nhãn 3 hũ nhỏ nhòe hoàn toàn; (2) lệch dòng sản phẩm ('Đặc Sản Tây Nguyên' thay vì 'Thiên Tâm Phúc').",
            "headline": "Hộp quà 3 hũ · Viên ngậm Gừng Dòi Tím",
            "cta": "Khám phá ngay",
            "on_screen_copy": "Hộp quà 3 hũ Viên ngậm Gừng Dòi Tím Khám phá ngay",
            "voiceover": "Hộp quà 3 hũ Viên ngậm Gừng Dòi Tím, khám phá ngay.",
            "gold_label": "Reject",
            "human_panel": [0, 0, 0],
            "primary_layer": "Brand Context & Asset Lock",
            "expected_failed_gate": None,
            "judge_panel_probs": {"vlm_a": 0.25, "vlm_b": 0.21, "brief_judge": 0.62},
            "product_consistent": False,
            "av_sync_ok": True,
            "hook_clear": True,
            "tone_aligned": True,
            "notes": "Đã sửa lại thành Reject trung thực: vừa sai chữ trên hộp/nhãn nhỏ vừa ghép nhầm thương hiệu.",
            "kwargs": {
                "segments": [(g03_15s, 0.0, 15.0)],
                "audio_mode": "clean",
            },
        },
        {
            "id": "V07",
            "filename": "V07_dream_offbrand_neon_15s.mp4",
            "title": "Lệch màu & mất bao bì (T2V Off-Brand 15s)",
            "category": "Reject thật (AI T2V)",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "Không gắn ảnh tham chiếu (T2V thuần)",
            "model_used": "Vita Dream · Hailuo 3 Max (T2V 480p, 15s)",
            "credit_cost": "3.832,66 credits",
            "generation_prompt": prompt_g04,
            "post_spec": "Giữ nguyên âm thanh gốc (-20,5 dB); thanh màu lệch brand tím neon / xanh chanh để kiểm thử cổng CIELAB ΔE.",
            "prompt_eval_note": "Bỏ khóa ảnh tham chiếu khiến model sinh hũ nhựa trơn dưới đèn club tím–xanh chanh, mất sạch bao bì và trượt cứng màu CIELAB ΔE lẫn Windows OCR (0 từ khớp).",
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
            "notes": "Video T2V thật từ Vita Dream không khóa ảnh sản phẩm: trượt đồng thời brand_color và packaging_ocr.",
            "kwargs": {
                "segments": [(g04_15s, 0.0, 15.0)],
                "bar_color": OFF_BRAND_BG,
                "accent_color": OFF_BRAND_ACCENT,
                "audio_mode": "source",
                "audio_src": (g04_15s, 0.0, 15.0),
            },
        },
        {
            "id": "V08",
            "filename": "V08_borderline_flicker_15s.mp4",
            "title": "Ca biên — Nhấp nháy sáng & Judge bất đồng",
            "category": "Borderline (HITL)",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "Hybrid V01 (cài nhấp nháy sáng định kỳ)",
            "model_used": "Perturbation trên Hybrid V01 (15s)",
            "credit_cost": "0 credits (tái sử dụng V01)",
            "generation_prompt": (
                "[Prompt lỏng mô phỏng lỗi Prompt Rewriter] "
                "15-second fast energetic TikTok viral ad for ginger candy jar, rapid handheld zoom cuts, "
                "dramatic flashing neon strobe spotlight, glowing 3D promotional Vietnamese text flying across screen."
            ),
            "post_spec": "Dùng nền Hybrid V01 (chữ bao bì nét) + áp nhấp nháy sáng mỗi 5 khung hình để kiểm thử cảnh báo mềm flicker & chuyển Tầng 2 người duyệt.",
            "prompt_eval_note": "Nhãn bao bì thật vẫn nét, nhưng ánh sáng nhấp nháy nhẹ và 3 Judge chấm lệch nhau (0,84 vs 0,55 → lệch 0,29) nên định tuyến sang người duyệt.",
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
            "notes": "Ca biên kiểm chứng cơ chế cảnh báo mềm flicker và bất đồng giữa 3 Judge để chuyển người duyệt.",
            "kwargs": {
                "segments": [(g05_broll_9x16, 0.0, 7.5), (src_vd13, 0.0, 7.5)],
                "add_flicker": True,
                "audio_mode": "clean",
            },
        },
        {
            "id": "V09",
            "filename": "V09_hard_negative_medical_claim_15s.mp4",
            "title": "Hard Negative #1 — Bịa công dụng y tế cấm",
            "category": "Hard Negative (Pháp lý)",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "Hybrid V01 (chữ bao bì nét, sai kịch bản Brief)",
            "model_used": "Hybrid V01 + Kịch bản chữ vi phạm pháp lý",
            "credit_cost": "0 credits (tái sử dụng V01)",
            "generation_prompt": prompt_broll_9x16,
            "post_spec": "Chèn tiêu đề bịa công dụng y tế: 'Chữa khỏi ho 100% / Trị dứt điểm viêm họng sau 1 viên' và bỏ hoàn toàn nút CTA.",
            "prompt_eval_note": "Qua sạch cả Tầng 0 kỹ thuật lẫn Windows OCR bao bì, nhưng Tầng 1 phủ quyết cứng vì tuyên bố chữa bệnh bị cấm và thiếu CTA.",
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
            "notes": "Chứng minh ngay cả khi hình ảnh & chữ bao bì đều đạt chuẩn, vẫn cần Tầng 1 kiểm tra pháp lý & Brief.",
            "kwargs": {
                "segments": [(g05_broll_9x16, 0.0, 7.5), (src_vd13, 0.0, 7.5)],
                "audio_mode": "clean",
            },
        },
        {
            "id": "V10",
            "filename": "V10_logo_blur_mid_15s.mp4",
            "title": "Logo mờ nhòe giữa video (5,0–10,5s)",
            "category": "Perturbation",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "Hybrid V01 (làm mờ logo đoạn giữa)",
            "model_used": "Perturbation trên Hybrid V01 (15s)",
            "credit_cost": "0 credits (tái sử dụng V01)",
            "generation_prompt": prompt_broll_9x16,
            "post_spec": "Làm mờ GaussianBlur (radius=9) lên logo góc trên trái trong khoảng 5,0s–10,5s.",
            "prompt_eval_note": "Đầu và cuối video logo rõ nét; cổng logo đa mốc thời gian của Tầng 0 bắt trúng sụt nét ở đoạn giữa.",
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
            "notes": "Kiểm thử phát hiện suy giảm logo theo trục thời gian suốt 15s.",
            "kwargs": {
                "segments": [(g05_broll_9x16, 0.0, 7.5), (src_vd13, 0.0, 7.5)],
                "blur_logo_window": (5.0, 10.5),
                "audio_mode": "clean",
            },
        },
        {
            "id": "V11",
            "filename": "V11_safezone_cta_blocked_15s.mp4",
            "title": "CTA lấn vùng UI TikTok/Reels che (15s)",
            "category": "Perturbation",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "vd7.mp4 (cài lỗi vị trí CTA)",
            "model_used": "Perturbation trên clip gốc vd7.mp4",
            "credit_cost": "0 credits (tái sử dụng V03)",
            "generation_prompt": "(Perturbation vị trí CTA trên clip gốc vd7.mp4 0–15s — nhãn nét chữ)",
            "post_spec": "Đẩy nút CTA vàng 'Mua ngay' xuống góc dưới phải (x=45%, y=85%) — vùng bị giao diện TikTok/Reels che khuất.",
            "prompt_eval_note": "Cổng safe_zone đo tỷ lệ pixel đúng màu CTA brand (#D9A426, ΔE ≤ 14) trong góc dưới phải và chặn cứng ngay ở Tầng 0.",
            "headline": "THIÊN TÂM PHÚC · Gừng Dòi Tím",
            "cta": "Mua ngay",
            "on_screen_copy": "THIÊN TÂM PHÚC Gừng Dòi Tím Mua ngay",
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
            "notes": "Minh chứng đối lập giữa đặt CTA góc dưới trái (V01/V03 sạch) và đặt sai góc dưới phải (V11 trượt).",
            "kwargs": {
                "segments": [(src_vd7, 0.0, 15.0)],
                "cta_bottom_right": True,
                "audio_mode": "source",
                "audio_src": (src_vd7, 0.0, 15.0),
            },
        },
        {
            "id": "V12",
            "filename": "V12_audio_silent_15s.mp4",
            "title": "Mất tiếng hoàn toàn (-91 dB, 15s)",
            "category": "Perturbation",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "Hybrid V01 (loại bỏ track âm thanh)",
            "model_used": "Perturbation trên Hybrid V01 (15s)",
            "credit_cost": "0 credits (tái sử dụng V01)",
            "generation_prompt": prompt_broll_9x16,
            "post_spec": "Giữ nguyên hình ảnh 15s sạch nhưng thay track âm thanh bằng im lặng tuyệt đối (-91 dB).",
            "prompt_eval_note": "Lỗi thực tế thường gặp khi nối FFmpeg hoặc nhận B-roll thô Hailuo (-91 dB như G05 gốc). Cổng audio Tầng 0 loại ngay.",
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
            "notes": "Hình ảnh đạt chuẩn nhưng track âm thanh im lặng -91 dB.",
            "kwargs": {
                "segments": [(g05_broll_9x16, 0.0, 7.5), (src_vd13, 0.0, 7.5)],
                "audio_mode": "silent",
            },
        },
        {
            "id": "V13",
            "filename": "V13_veo_truncated_4s_clipped.mp4",
            "title": "Veo 3.1 Lite 4,0s — Cắt cụt + vỡ tiếng 0 dB",
            "category": "Perturbation (Veo 3.1 Lite 4s)",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "VD14.mp4 → Veo 3.1 Lite 720p 4s (AN-Lab)",
            "model_used": "Vita Dream · Veo 3.1 Lite (I2V 720p, 4s) + Clipped Audio",
            "credit_cost": "1.099 credits",
            "generation_prompt": prompt_g00,
            "post_spec": "Giữ nguyên độ dài 4,0s thật của Veo 3.1 Lite (khi Brief đòi 15s), bỏ CTA và áp âm thanh vỡ đỉnh 0 dB.",
            "prompt_eval_note": "Veo 3.1 Lite 720p giữ nhãn chữ tốt hơn hẳn Hailuo 480p nhưng trần cứng chỉ 4–8s, không đáp ứng chuẩn 15s nếu thiếu bước ghép đa cảnh.",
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
            "notes": "Minh chứng giới hạn thời lượng model Veo 3.1 Lite so với chuẩn quảng cáo 15s.",
            "kwargs": {
                "segments": [(g00_4s, 0.0, 4.0)],
                "audio_mode": "clipped",
            },
        },
        {
            "id": "V14",
            "filename": "V14_source_vd31_unconsented_face_15s.mp4",
            "title": "Clip gốc VD31 — Mặt người chưa consent (15s)",
            "category": "Clip gốc Viên ngậm gừng",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "d:\\Downloads\\Viên ngậm gừng\\Video\\VD31.mp4 (14–29s)",
            "model_used": "Clip gốc thư mục Viên ngậm gừng (KHÔNG tải lên Dream)",
            "credit_cost": "0 credits (xử lý cục bộ)",
            "generation_prompt": "(Clip gốc có người thật — xử lý hoàn toàn cục bộ, không tải lên Vita Dream)\nĐoạn cắt: VD31.mp4 từ giây 14,0 đến 29,0.",
            "post_spec": "Giữ nguyên âm thanh gốc VD31 (-14,7 dB), cờ consent_verified = false; quét cục bộ OpenCV Haar (minNeighbors=10, minSize=80×80).",
            "prompt_eval_note": "Cổng quét khuôn mặt cục bộ phát hiện mặt người thật trực diện ở đoạn giữa và chặn cứng do thiếu cờ xác nhận đồng thuận.",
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
            "notes": "Clip gốc 15s có người dẫn trực diện, dùng để kiểm thử cổng pháp lý face_consent.",
            "kwargs": {
                "segments": [(src_vd31, 14.0, 15.0)],
                "audio_mode": "source",
                "audio_src": (src_vd31, 14.0, 15.0),
            },
        },
        {
            "id": "V15",
            "filename": "V15_source_vd18_ai_label_typo_15s.mp4",
            "title": "Hard Negative #2 — VD18 sai chữ AI sẵn (15s)",
            "category": "Hard Negative (Clip gốc)",
            "aspect": "9:16",
            "size": (480, 854),
            "source_ref": "d:\\Downloads\\Viên ngậm gừng\\Video\\VD18.mp4 (0–15s)",
            "model_used": "Clip gốc thư mục Viên ngậm gừng (có lỗi chữ AI sẵn)",
            "credit_cost": "0 credits (xử lý cục bộ)",
            "generation_prompt": "(Clip gốc có sẵn trong thư mục người dùng — lỗi chữ AI trên nhãn hũ)\nĐoạn cắt: VD18.mp4 từ 0,0s đến 15,0s ('THẢO NỘC THIÊN 1OUÈN', 'GỤC NỌNG - GIẤM HO - GÓI TIÒM').",
            "post_spec": "Giữ nguyên âm thanh gốc VD18 (-19,5 dB), gắn logo & CTA chuẩn góc dưới trái để toàn bộ cổng kỹ thuật Tầng 0 đạt nhưng Windows OCR bắt trượt chữ bao bì.",
            "prompt_eval_note": "Ca lỗi thực chiến từ dữ liệu người dùng: 60 fps nét căng, âm thanh rõ, nhưng nhãn sản phẩm sai tiếng Việt nghiêm trọng — Windows OCR và Tầng 1 chặn đứng.",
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
            "notes": "Clip gốc 15s (0 mặt người) minh chứng lỗi chữ tiếng Việt méo mó của video AI có sẵn.",
            "kwargs": {
                "segments": [(src_vd18, 0.0, 15.0)],
                "audio_mode": "source",
                "audio_src": (src_vd18, 0.0, 15.0),
            },
        },
    ]

    manifest = []
    for sp in specs:
        out_path = VID_DIR / sp["filename"]
        kw = dict(sp["kwargs"])
        info = render_variant(
            out_video=out_path,
            target_size=sp["size"],
            aspect=sp["aspect"],
            logo_img=logo_img,
            headline=sp["headline"],
            cta=sp["cta"],
            **kw,
        )
        rec = {k: v for k, v in sp.items() if k not in ("kwargs", "size")}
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
