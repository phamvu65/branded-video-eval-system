"""Tier-0 deterministic automated gates computed directly from real video pixels and audio."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np

SHARED_DIR = Path(__file__).resolve().parents[2] / "shared"
if str(SHARED_DIR) not in sys.path:
    sys.path.insert(0, str(SHARED_DIR))
from ffmpeg_path import get_ffmpeg
from ocr_check import inspect_packaging_ocr


def hex_to_lab(hex_color: str) -> np.ndarray:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    bgr = np.uint8([[[b, g, r]]])
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)[0, 0]
    # Convert OpenCV 8-bit Lab to approximate CIE L*a*b*
    return np.array([lab[0] * (100.0 / 255.0), lab[1] - 128.0, lab[2] - 128.0], dtype=np.float32)


def delta_e_76(lab1: np.ndarray, lab2: np.ndarray) -> float:
    return float(np.linalg.norm(lab1 - lab2))


def probe_video_and_audio(video_path: Path) -> dict[str, Any]:
    ffmpeg = get_ffmpeg()
    res = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(video_path), "-af", "volumedetect", "-vn", "-f", "null", "-"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    stderr = res.stderr

    dur_m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    duration = (
        int(dur_m.group(1)) * 3600 + int(dur_m.group(2)) * 60 + float(dur_m.group(3))
        if dur_m
        else 0.0
    )

    vid_m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5}).*?(\d+(?:\.\d+)?)\s*fps", stderr)
    width = int(vid_m.group(1)) if vid_m else 0
    height = int(vid_m.group(2)) if vid_m else 0
    fps = float(vid_m.group(3)) if vid_m else 0.0

    has_audio = "Audio:" in stderr
    mean_m = re.search(r"mean_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", stderr)
    max_m = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", stderr)
    mean_db = float(mean_m.group(1)) if mean_m else -91.0
    max_db = float(max_m.group(1)) if max_m else -91.0

    # Also read frame count & size from OpenCV as cross-check
    cap = cv2.VideoCapture(str(video_path))
    if width == 0:
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if fps == 0.0:
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
    frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    if duration == 0.0 and fps > 0:
        duration = frame_count / fps

    return {
        "width": width,
        "height": height,
        "aspect": "16:9" if width >= height else "9:16",
        "fps": round(fps, 2),
        "duration_sec": round(duration, 2),
        "frame_count": frame_count,
        "file_size_kb": round(video_path.stat().st_size / 1024.0, 1),
        "has_audio": has_audio,
        "mean_volume_db": round(mean_db, 2),
        "max_volume_db": round(max_db, 2),
    }


def extract_frames_at_ratios(video_path: Path, ratios: list[float]) -> list[tuple[float, np.ndarray]]:
    cap = cv2.VideoCapture(str(video_path))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frames: list[tuple[float, np.ndarray]] = []
    if total <= 0:
        cap.release()
        return frames
    for r in ratios:
        idx = min(max(int(total * r), 0), max(total - 1, 0))
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if ok:
            frames.append((round(idx / max(fps, 1.0), 2), frame))
    cap.release()
    return frames


def check_brand_color(frame: np.ndarray, aspect: str, brand_kit: dict[str, Any]) -> dict[str, Any]:
    h, w = frame.shape[:2]
    # Sample brand lower-third bar region (where branded graphic overlay lives)
    if aspect == "16:9":
        roi = frame[int(h * 0.78) : int(h * 0.90), int(w * 0.08) : int(w * 0.92)]
    else:
        roi = frame[int(h * 0.14) : int(h * 0.24), int(w * 0.08) : int(w * 0.92)]

    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
    # Find dominant bar background (low-to-mid saturation dark band) & accent line (high saturation)
    lab_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_roi[:, :, 0] *= 100.0 / 255.0
    lab_roi[:, :, 1] -= 128.0
    lab_roi[:, :, 2] -= 128.0

    target_primary = hex_to_lab(brand_kit["palette"]["primary_color"])
    target_accent = hex_to_lab(brand_kit["palette"]["accent_color"])

    # Compute pixel-wise distance to target primary (#6E1423) & accent (#D9A426)
    dist_primary = np.linalg.norm(lab_roi - target_primary, axis=2)
    dist_accent = np.linalg.norm(lab_roi - target_accent, axis=2)

    primary_match_pct = float(np.mean(dist_primary <= brand_kit["color_thresholds"]["max_delta_e_primary"])) * 100.0
    accent_match_pct = float(np.mean(dist_accent <= brand_kit["color_thresholds"]["max_delta_e_accent"])) * 100.0

    # Measure median Delta E among bright saturated accent pixels vs gold (#D9A426: S~210, V~217)
    sat_mask = (hsv[:, :, 1] > 100) & (hsv[:, :, 2] > 140)
    if np.any(sat_mask):
        median_accent_lab = np.median(lab_roi[sat_mask], axis=0)
        accent_delta_e = delta_e_76(median_accent_lab, target_accent)
    else:
        accent_delta_e = 99.0

    # Measure dominant dark band vs burgundy (#6E1423: V~110)
    dark_mask = (hsv[:, :, 2] < 130) & (hsv[:, :, 2] > 15)
    if np.any(dark_mask):
        median_bg_lab = np.median(lab_roi[dark_mask], axis=0)
        bg_delta_e = delta_e_76(median_bg_lab, target_primary)
    else:
        bg_delta_e = float(np.percentile(dist_primary, 25))

    passed = (
        accent_delta_e <= brand_kit["color_thresholds"]["max_delta_e_accent"]
        and bg_delta_e <= brand_kit["color_thresholds"]["max_delta_e_primary"]
        and accent_match_pct >= 0.4
    )
    return {
        "passed": bool(passed),
        "bg_delta_e": round(bg_delta_e, 2),
        "accent_delta_e": round(accent_delta_e, 2),
        "primary_coverage_pct": round(primary_match_pct, 2),
        "accent_coverage_pct": round(accent_match_pct, 2),
    }


def check_logo_presence_and_sharpness(
    frames: list[tuple[float, np.ndarray]],
    logo_template_path: Path,
    brand_kit: dict[str, Any],
) -> dict[str, Any]:
    tmpl = cv2.imread(str(logo_template_path), cv2.IMREAD_COLOR)
    if tmpl is None:
        return {"passed": False, "min_score": 0.0, "timeline": [], "error": "Missing logo template"}

    tmpl_gray = cv2.cvtColor(tmpl, cv2.COLOR_BGR2GRAY)
    ref_sharpness = float(cv2.Laplacian(tmpl_gray, cv2.CV_64F).var())
    min_score_thr = float(brand_kit["logo"]["min_match_score"])
    min_sharp_ratio = float(brand_kit["logo"]["min_sharpness_ratio"])

    timeline = []
    worst_score = 1.0
    worst_sharp_ratio = 10.0

    for t_sec, frame in frames:
        fh, fw = frame.shape[:2]
        # Allow slight scale variation around expected corner badge
        best_val = -1.0
        best_loc = (0, 0)
        best_size = (tmpl.shape[1], tmpl.shape[0])
        frame_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        for scale in (0.75, 0.9, 1.0, 1.15):
            tw = max(int(tmpl.shape[1] * scale), 16)
            th = max(int(tmpl.shape[0] * scale), 16)
            if tw >= fw or th >= fh:
                continue
            resized = cv2.resize(tmpl_gray, (tw, th), interpolation=cv2.INTER_AREA)
            res = cv2.matchTemplate(frame_gray, resized, cv2.TM_CCOEFF_NORMED)
            _, max_val, _, max_loc = cv2.minMaxLoc(res)
            if max_val > best_val:
                best_val = float(max_val)
                best_loc = max_loc
                best_size = (tw, th)

        x, y = best_loc
        tw, th = best_size
        patch = frame_gray[y : y + th, x : x + tw]
        sharp = float(cv2.Laplacian(patch, cv2.CV_64F).var()) if patch.size else 0.0
        sharp_ratio = sharp / max(ref_sharpness, 1.0)
        ok = (best_val >= min_score_thr) and (sharp_ratio >= min_sharp_ratio)
        worst_score = min(worst_score, best_val)
        worst_sharp_ratio = min(worst_sharp_ratio, sharp_ratio)
        timeline.append(
            {
                "t": t_sec,
                "match_score": round(best_val, 3),
                "sharpness_ratio": round(sharp_ratio, 3),
                "passed": bool(ok),
            }
        )

    all_ok = all(item["passed"] for item in timeline) and len(timeline) > 0
    return {
        "passed": bool(all_ok),
        "min_score": round(worst_score, 3),
        "min_sharpness_ratio": round(worst_sharp_ratio, 3),
        "timeline": timeline,
    }


def check_safe_zone(frame: np.ndarray, aspect: str, brand_kit: dict[str, Any]) -> dict[str, Any]:
    h, w = frame.shape[:2]
    spec = brand_kit["safe_zone"][aspect]
    target_accent = hex_to_lab(brand_kit["palette"]["accent_color"])
    if aspect == "9:16":
        # TikTok / Reels bottom-right UI occlusion box (where CTA/buttons get covered)
        occ_y0, occ_y1 = int(h * (1.0 - spec["bottom_pct"])), h
        occ_x0, occ_x1 = int(w * 0.42), w
        zone = frame[occ_y0:occ_y1, occ_x0:occ_x1]
        lab = cv2.cvtColor(zone, cv2.COLOR_BGR2LAB).astype(np.float32)
        lab[:, :, 0] *= 100.0 / 255.0
        lab[:, :, 1] -= 128.0
        lab[:, :, 2] -= 128.0
        # Exact CIELAB distance to solid brand accent CTA (#D9A426) avoids false triggers on warm amber ginger tea
        accent_de14 = float(np.mean(np.linalg.norm(lab - target_accent, axis=2) <= 14.0)) * 100.0
        gray = cv2.cvtColor(zone, cv2.COLOR_BGR2GRAY)
        bright_pct = float(np.mean(gray > 235)) * 100.0
        intrusion_score = round(accent_de14, 2)
        passed = accent_de14 < 10.0
        status = "fail" if accent_de14 >= 12.0 else ("warn" if not passed else "pass")
        gold_intrusion = accent_de14
    else:
        # 16:9 outer 4% border bleed check for brand graphic elements
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB).astype(np.float32)
        lab[:, :, 0] *= 100.0 / 255.0
        lab[:, :, 1] -= 128.0
        lab[:, :, 2] -= 128.0
        dist = np.linalg.norm(lab - target_accent, axis=2)
        mask_b = np.zeros((h, w), dtype=bool)
        mask_b[: int(h * 0.04), :] = True
        mask_b[int(h * 0.96) :, :] = True
        mask_b[:, : int(w * 0.04)] = True
        mask_b[:, int(w * 0.96) :] = True
        gold_intrusion = float(np.mean(dist[mask_b] <= 14.0)) * 100.0
        intrusion_score = round(gold_intrusion, 2)
        passed = gold_intrusion < 2.0
        status = "pass" if passed else "warn"
        bright_pct = 0.0

    return {
        "passed": bool(passed),
        "status": status,
        "intrusion_score": intrusion_score,
        "accent_intrusion_pct": round(gold_intrusion, 2),
        "bright_text_pct": round(bright_pct, 2),
    }


def check_face_and_consent(
    frames: list[tuple[float, np.ndarray]],
    consent_verified: bool,
) -> dict[str, Any]:
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    cascade = cv2.CascadeClassifier(cascade_path)
    detections = []
    for t_sec, frame in frames:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=10, minSize=(80, 80))
        if len(faces) > 0:
            detections.append({"t": t_sec, "count": int(len(faces))})
    has_person = len(detections) > 0
    passed = (not has_person) or consent_verified
    return {
        "passed": bool(passed),
        "face_detected": bool(has_person),
        "consent_verified": bool(consent_verified),
        "detections": detections,
    }


def check_temporal_flicker(video_path: Path, max_flicker: float) -> dict[str, Any]:
    cap = cv2.VideoCapture(str(video_path))
    prev_luma = None
    diffs = []
    step = 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if step % 3 == 0:
            small = cv2.resize(frame, (160, 90))
            luma = float(np.mean(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)))
            if prev_luma is not None:
                diffs.append(abs(luma - prev_luma))
            prev_luma = luma
        step += 1
    cap.release()
    mean_diff = float(np.mean(diffs)) if diffs else 0.0
    max_diff = float(np.max(diffs)) if diffs else 0.0
    # Flicker metric: spikes between sampled frames
    score = round(mean_diff * 0.4 + max_diff * 0.6, 2)
    passed = score <= max_flicker
    status = "pass" if passed else ("warn" if score <= max_flicker * 1.35 else "fail")
    return {
        "passed": bool(passed),
        "status": status,
        "flicker_score": score,
        "mean_luma_jump": round(mean_diff, 2),
        "max_luma_jump": round(max_diff, 2),
    }


def run_tier0(
    video_path: Path,
    logo_template_path: Path,
    brand_kit: dict[str, Any],
    consent_verified: bool = False,
) -> dict[str, Any]:
    tech = probe_video_and_audio(video_path)
    frames = extract_frames_at_ratios(video_path, [0.12, 0.35, 0.50, 0.68, 0.85])
    rep_frame = frames[len(frames) // 2][1] if frames else np.zeros((360, 640, 3), dtype=np.uint8)

    color = check_brand_color(rep_frame, tech["aspect"], brand_kit)
    logo = check_logo_presence_and_sharpness(frames, logo_template_path, brand_kit)
    safe = check_safe_zone(rep_frame, tech["aspect"], brand_kit)
    face = check_face_and_consent(frames, consent_verified)
    flicker = check_temporal_flicker(video_path, brand_kit["video"]["max_flicker_score"])
    # Run real Windows WinRT OCR on packaging frames across the full 15s timeline (masks out composited overlays)
    ocr_frames = extract_frames_at_ratios(video_path, [0.18, 0.35, 0.50, 0.62, 0.85])
    pkg_ocr = inspect_packaging_ocr(ocr_frames, tech["aspect"])

    audio_ok = (
        tech["has_audio"]
        and tech["mean_volume_db"] > brand_kit["audio"]["silence_threshold_db"]
        and tech["max_volume_db"] < brand_kit["audio"]["clip_peak_db"]
    )
    dur_ok = (
        brand_kit["video"]["min_duration_sec"]
        <= tech["duration_sec"]
        <= brand_kit["video"]["max_duration_sec"]
    )

    gates = {
        "duration": {
            "label": "Thời lượng chuẩn",
            "passed": bool(dur_ok),
            "severity": "hard",
            "value": f"{tech['duration_sec']:.2f}s",
            "threshold": f"{brand_kit['video']['min_duration_sec']}–{brand_kit['video']['max_duration_sec']}s",
        },
        "audio": {
            "label": "Âm thanh (im lặng / vỡ tiếng)",
            "passed": bool(audio_ok),
            "severity": "hard",
            "value": f"TB {tech['mean_volume_db']:.1f} dB / Đỉnh {tech['max_volume_db']:.1f} dB",
            "threshold": f"> {brand_kit['audio']['silence_threshold_db']} dB & < {brand_kit['audio']['clip_peak_db']} dB",
        },
        "brand_color": {
            "label": "Màu thương hiệu (CIELAB ΔE)",
            "passed": color["passed"],
            "severity": "hard",
            "value": f"Nền ΔE={color['bg_delta_e']} / Điểm nhấn ΔE={color['accent_delta_e']}",
            "threshold": f"≤ {brand_kit['color_thresholds']['max_delta_e_primary']} / ≤ {brand_kit['color_thresholds']['max_delta_e_accent']}",
        },
        "logo": {
            "label": "Hiện diện & độ nét logo",
            "passed": logo["passed"],
            "severity": "hard",
            "value": f"Match thấp nhất {logo['min_score']:.2f} / Nét {logo['min_sharpness_ratio']:.2f}",
            "threshold": f"≥ {brand_kit['logo']['min_match_score']} / ≥ {brand_kit['logo']['min_sharpness_ratio']}",
        },
        "safe_zone": {
            "label": "Vùng an toàn UI (Safe-zone)",
            "passed": safe["passed"],
            "severity": "soft" if safe["status"] == "warn" else "hard",
            "value": f"Xâm lấn nút màu brand {safe['intrusion_score']:.2f}%",
            "threshold": "< 10.0% (9:16) / < 2.0% (16:9)",
        },
        "face_consent": {
            "label": "Người thật & Đồng thuận",
            "passed": face["passed"],
            "severity": "hard",
            "value": ("Phát hiện mặt người, chưa consent" if (face["face_detected"] and not consent_verified) else ("Không có mặt người" if not face["face_detected"] else "Có consent")),
            "threshold": "Không mặt hoặc đã xác nhận consent",
        },
        "flicker": {
            "label": "Ổn định sáng giữa khung hình",
            "passed": flicker["passed"],
            "severity": "soft",
            "value": f"Flicker {flicker['flicker_score']} (đỉnh {flicker['max_luma_jump']})",
            "threshold": f"≤ {brand_kit['video']['max_flicker_score']}",
        },
        "packaging_ocr": {
            "label": "Chữ trên bao bì (Windows OCR)",
            "passed": pkg_ocr["passed"],
            "severity": "soft",
            "value": (
                f"Khớp {pkg_ocr['matched_count']} từ · Lỗi: {', '.join(pkg_ocr['corrupt_hits'][:3])}"
                if pkg_ocr["corrupt_hits"]
                else f"Khớp {pkg_ocr['matched_count']} từ khóa chuẩn"
            ),
            "threshold": "≥ 6 từ khớp & 0 mẫu lỗi chữ AI",
        },
    }

    hard_failed = [k for k, g in gates.items() if g["severity"] == "hard" and not g["passed"]]
    soft_warned = [k for k, g in gates.items() if g["severity"] == "soft" and not g["passed"]]

    return {
        "passed": len(hard_failed) == 0,
        "hard_failed": hard_failed,
        "soft_warned": soft_warned,
        "tech": tech,
        "gates": gates,
        "details": {
            "color": color,
            "logo": logo,
            "safe_zone": safe,
            "face": face,
            "flicker": flicker,
            "packaging_ocr": pkg_ocr,
        },
    }


if __name__ == "__main__":
    kit = json.loads((Path(__file__).resolve().parents[1] / "data" / "brand_kit.json").read_text(encoding="utf-8"))
    print("Loaded brand kit:", kit["brand_name"])
