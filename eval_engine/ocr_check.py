"""Real packaging-text OCR check using Windows built-in WinRT OcrEngine.

Masks out our own composited brand overlays (top-left logo, headline bar, CTA button)
so OCR reads ONLY text actually printed on the product packaging inside the video frame.
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path
from typing import Any

import cv2
import numpy as np

# Expected ASCII-normalized tokens on authentic Thiên Tâm Phúc ginger lozenge packaging
EXPECTED_KEYWORDS = {
    "THIEN", "TAM", "PHUC", "THAO", "MOC", "NHIEN",
    "VIEN", "NGAM", "GUNG", "DOI", "TIM", "HONG", "GIAM",
    "HO", "DAY", "DOM", "DIU",
}

# Known AI-garbled Vietnamese packaging errors observed in real model outputs
CORRUPT_PATTERNS = [
    r"\bTHAN\b",
    r"\bDOC\b",
    r"\bTHENE?\b",
    r"\bNHEIEN\b",
    r"\bTHEM\b",
    r"\bAOM\b",
    r"\bEOM\b",
    r"\bNPR",
    r"1OU",
    r"11-1",
    r"\bGUC\b",
    r"\bTIOM\b",
    r"\bTHEN\b",
    r"\bTRAG\b",
    r"\bNOC\b",
    r"\bNONG\b",
    r"TOUTN",
    r"ROUTN",
    r"NU6C",
    r"\bSAN\b.*\bNPR",
    r"\bHOP\b.*\bQUA\b",
]


def strip_accents_upper(text: str) -> str:
    # Handle OCR common artifacts (ü -> u, ö -> o, å -> a, Ä -> A, Đ -> D)
    s = (
        text.replace("Đ", "D").replace("đ", "d")
        .replace("ü", "u").replace("Ü", "U")
        .replace("ö", "o").replace("Ö", "O")
        .replace("å", "a").replace("Å", "A")
    )
    nfkd = unicodedata.normalize("NFKD", s)
    ascii_only = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", ascii_only.upper()).strip()


def mask_overlay_regions(frame_bgr: np.ndarray, aspect: str) -> np.ndarray:
    """Paint neutral gray over our own composited overlays so OCR inspects packaging only."""
    masked = frame_bgr.copy()
    h, w = masked.shape[:2]
    fill = (128, 128, 128)
    if aspect == "16:9":
        # Top-left logo badge
        cv2.rectangle(masked, (0, 0), (int(w * 0.28), int(h * 0.17)), fill, -1)
        # Bottom lower-third headline + CTA bar
        cv2.rectangle(masked, (int(w * 0.04), int(h * 0.76)), (int(w * 0.96), int(h * 0.94)), fill, -1)
    else:
        # Top-left logo badge + top headline banner
        cv2.rectangle(masked, (0, 0), (w, int(h * 0.26)), fill, -1)
        # Mask clean bottom-left CTA zone and perturbed bottom-right CTA zone
        cv2.rectangle(masked, (int(w * 0.02), int(h * 0.70)), (int(w * 0.44), int(h * 0.80)), fill, -1)
        cv2.rectangle(masked, (int(w * 0.42), int(h * 0.83)), (int(w * 0.92), int(h * 0.94)), fill, -1)
    return masked


def _run_winrt_ocr_batch(image_paths: list[Path]) -> dict[str, str]:
    """Invoke Windows WinRT OcrEngine once for a batch of PNG/JPG paths."""
    if not image_paths:
        return {}
    escaped = ", ".join("'" + str(p).replace("'", "''") + "'" for p in image_paths)
    ps_script = f"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' }})[0]
Function Await($WinRtTask, $ResultType) {{
  $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
  $netTask = $asTask.Invoke($null, @($WinRtTask))
  $netTask.Wait(-1) | Out-Null
  $netTask.Result
}}
[Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType=WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null
$ocr = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
$paths = @({escaped})
$out = @{{}}
foreach ($p in $paths) {{
  $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($p)) ([Windows.Storage.StorageFile])
  $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
  $dec = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
  $bmp = Await ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
  $res = Await ($ocr.RecognizeAsync($bmp)) ([Windows.Media.Ocr.OcrResult])
  $out[$p] = [string]$res.Text
  $stream.Dispose()
}}
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$out | ConvertTo-Json -Compress
"""
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode != 0:
        raise RuntimeError(f"WinRT OCR failed: {res.stderr.strip()}")
    raw = res.stdout.strip()
    if not raw:
        return {}
    return json.loads(raw)


def inspect_packaging_ocr(
    frames: list[tuple[float, np.ndarray]],
    aspect: str,
) -> dict[str, Any]:
    """Run Windows OCR over masked frames and judge packaging text fidelity."""
    if not frames:
        return {
            "passed": False,
            "has_label_text": False,
            "matched_keywords": [],
            "matched_count": 0,
            "corrupt_hits": [],
            "ocr_snippet": "",
            "reason": "Không đọc được khung hình để OCR.",
        }

    # Upscale 2x slightly so WinRT OCR catches curved small packaging lines accurately
    with tempfile.TemporaryDirectory(prefix="pkg_ocr_") as tmp:
        tmp_dir = Path(tmp)
        paths: list[Path] = []
        for idx, (_t, fr) in enumerate(frames):
            masked = mask_overlay_regions(fr, aspect)
            up = cv2.resize(masked, (0, 0), fx=1.6, fy=1.6, interpolation=cv2.INTER_CUBIC)
            p = tmp_dir / f"f_{idx}.jpg"
            cv2.imwrite(str(p), up, [cv2.IMWRITE_JPEG_QUALITY, 92])
            paths.append(p)
        ocr_map = _run_winrt_ocr_batch(paths)

    per_frame: list[dict[str, Any]] = []
    all_matched: set[str] = set()
    all_corrupt_semantic: list[str] = []
    all_corrupt_mixed: list[str] = []
    best_snippet = ""
    best_score = -1

    for (t_sec, _fr), p in zip(frames, paths):
        text = ocr_map.get(str(p), "").strip()
        norm = strip_accents_upper(text)
        tokens = set(re.findall(r"[A-Z0-9]+", norm))
        matched = sorted(tokens & EXPECTED_KEYWORDS)
        sem_corrupt = []
        for pat in CORRUPT_PATTERNS:
            m = re.search(pat, norm)
            if m:
                sem_corrupt.append(m.group(0))
        mixed_tokens = [
            tok for tok in text.split()
            if (re.search(r"[A-Za-z]", tok) and re.search(r"[0-9@&]", tok) and len(tok) >= 3)
        ]
        sem_corrupt = sorted(set(sem_corrupt))
        mixed_tokens = sorted(set(mixed_tokens))

        all_matched.update(matched)
        for c in sem_corrupt:
            if c not in all_corrupt_semantic:
                all_corrupt_semantic.append(c)
        for c in mixed_tokens:
            if c not in all_corrupt_mixed:
                all_corrupt_mixed.append(c)
        per_frame.append({
            "t": t_sec,
            "text": text[:110],
            "matched": matched,
            "corrupt": sem_corrupt + (mixed_tokens if len(matched) < 10 else []),
        })
        if len(text) > best_score:
            best_score = len(text)
            best_snippet = text[:120]

    has_label_text = len(" ".join(x["text"] for x in per_frame).strip()) >= 8
    matched_list = sorted(all_matched)
    # Only treat mixed alpha-digit tokens as OCR corruption when label keyword confidence is low
    # (prevents English-only WinRT OCR diacritic misreads on sharp Vietnamese jars like VD13)
    effective_corrupt = list(all_corrupt_semantic)
    if len(matched_list) < 10:
        for c in all_corrupt_mixed:
            if c not in effective_corrupt:
                effective_corrupt.append(c)

    passed = (len(matched_list) >= 6) and (len(effective_corrupt) == 0)

    if not has_label_text:
        reason = "Không đọc được chữ nhãn thương hiệu chuẩn trên bao bì."
    elif effective_corrupt:
        reason = f"Phát hiện chữ bao bì méo/lỗi: {', '.join(effective_corrupt[:4])}."
    elif len(matched_list) < 6:
        reason = f"Thiếu từ khóa nhãn chuẩn ({len(matched_list)}/6 từ khớp)."
    else:
        reason = f"Khớp {len(matched_list)} từ khóa nhãn chuẩn, không thấy mẫu chữ lỗi."

    return {
        "passed": bool(passed),
        "has_label_text": bool(has_label_text),
        "matched_keywords": matched_list,
        "matched_count": len(matched_list),
        "corrupt_hits": effective_corrupt[:6],
        "ocr_snippet": best_snippet,
        "reason": reason,
        "timeline": per_frame,
    }
