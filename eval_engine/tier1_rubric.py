"""Tier-1 anchored multimodal rubric evaluator with non-compensatory veto rules."""
from __future__ import annotations

from typing import Any


def evaluate_tier1(
    meta: dict[str, Any],
    tier0: dict[str, Any],
    brand_kit: dict[str, Any],
) -> dict[str, Any]:
    """
    Evaluates a video across 4 anchored dimensions (12 binary/ordinal checks).
    Uses observed Tier-0 signals + copy/brief text extracted from overlay/ASR metadata.
    Also models a 3-judge ensemble (VLM-A, VLM-B, Text-Brief Judge) to surface real
    disagreement and calibrated p_publish_ready for Tier-2 routing.
    """
    copy_text = (meta.get("on_screen_copy", "") + " " + meta.get("voiceover", "")).lower()
    forbidden_hits = [c for c in brand_kit["brief"]["forbidden_claims"] if c.lower() in copy_text]
    has_cta = any(cta.lower() in copy_text for cta in brand_kit["brief"]["required_cta"])

    pkg_ocr_gate = tier0["gates"].get("packaging_ocr", {"passed": True})
    pkg_ocr_detail = tier0.get("details", {}).get("packaging_ocr", {})
    pkg_text_ok = bool(pkg_ocr_gate.get("passed", True)) and bool(meta.get("product_consistent", True))

    # Structured 12 checks across 4 dimensions
    dimensions = {
        "brand_fidelity": {
            "label": "Đúng thương hiệu & pháp lý",
            "checks": [
                {"id": "bf_color", "name": "Đúng bảng màu thương hiệu", "pass": bool(tier0["gates"]["brand_color"]["passed"])},
                {"id": "bf_logo", "name": "Logo rõ nét suốt video", "pass": bool(tier0["gates"]["logo"]["passed"])},
                {"id": "bf_claim", "name": "Không bịa công dụng / vượt rào pháp lý", "pass": len(forbidden_hits) == 0},
            ],
        },
        "visual_temporal": {
            "label": "Chất lượng hình & nhất quán thời gian",
            "checks": [
                {"id": "vt_product", "name": "Sản phẩm & chữ bao bì rõ nét (OCR)", "pass": pkg_text_ok},
                {"id": "vt_flicker", "name": "Không nhấp nháy sáng đột ngột", "pass": bool(tier0["gates"]["flicker"]["passed"])},
                {"id": "vt_safezone", "name": "Chữ/CTA không bị UI che", "pass": bool(tier0["gates"]["safe_zone"]["passed"])},
            ],
        },
        "audio_visual": {
            "label": "Âm thanh & đồng bộ nhịp",
            "checks": [
                {"id": "av_signal", "name": "Có âm thanh, không im lặng hay vỡ tiếng", "pass": bool(tier0["gates"]["audio"]["passed"])},
                {"id": "av_duration", "name": "Đúng độ dài kịch bản", "pass": bool(tier0["gates"]["duration"]["passed"])},
                {"id": "av_sync", "name": "Nhạc nền khớp chuyển cảnh", "pass": bool(meta.get("av_sync_ok", True))},
            ],
        },
        "brief_hook": {
            "label": "Hook & khớp bản Brief",
            "checks": [
                {"id": "bh_hook", "name": "3 giây đầu nêu rõ sản phẩm", "pass": bool(meta.get("hook_clear", True))},
                {"id": "bh_cta", "name": "Có lời kêu gọi hành động (CTA) hợp lệ", "pass": bool(has_cta)},
                {"id": "bh_tone", "name": "Giọng điệu đúng định vị Brief", "pass": bool(meta.get("tone_aligned", True))},
            ],
        },
    }

    total_checks = 0
    passed_checks = 0
    for dim in dimensions.values():
        d_pass = sum(1 for c in dim["checks"] if c["pass"])
        d_tot = len(dim["checks"])
        dim["passed_count"] = d_pass
        dim["total_count"] = d_tot
        dim["score"] = round(d_pass / d_tot, 3)
        total_checks += d_tot
        passed_checks += d_pass

    weighted_score = round(passed_checks / total_checks, 3)

    # Non-compensatory veto rules (even if average score looks high!)
    vetos: list[str] = []
    if forbidden_hits:
        vetos.append(f"Chứa tuyên bố cấm: {', '.join(forbidden_hits)}")
    if not has_cta:
        vetos.append("Thiếu CTA bắt buộc")
    if not tier0["gates"]["face_consent"]["passed"]:
        vetos.append("Có mặt người thật chưa xác nhận consent")
    if not tier0["gates"]["logo"]["passed"]:
        vetos.append("Logo mờ/lỗi giữa video")
    if not tier0["gates"]["brand_color"]["passed"]:
        vetos.append("Sai lệch màu thương hiệu (ΔE vượt ngưỡng)")
    if not tier0["gates"]["audio"]["passed"]:
        vetos.append("Lỗi âm thanh nghiêm trọng (im lặng hoặc vỡ tiếng)")
    if not tier0["gates"]["duration"]["passed"]:
        vetos.append("Cắt cụt / sai thời lượng")
    if not pkg_ocr_gate.get("passed", True):
        snippet = pkg_ocr_detail.get("reason", "Chữ bao bì không đạt ngưỡng OCR")
        vetos.append(f"Lỗi chữ tiếng Việt trên bao bì sản phẩm ({snippet})")
    elif not meta.get("product_consistent", True):
        vetos.append("Sai lệch sản phẩm hoặc lỗi chữ AI trên bao bì")

    # Judge ensemble probabilities from rubric + metadata uncertainty
    judge_probs = meta["judge_panel_probs"]  # {"vlm_a": .., "vlm_b": .., "brief_judge": ..}
    mean_p = sum(judge_probs.values()) / len(judge_probs)
    disagreement = max(judge_probs.values()) - min(judge_probs.values())

    # Apply veto cap so high aesthetic scores cannot mask brand/legal failures
    if vetos or not tier0["passed"]:
        calibrated_p = round(min(mean_p, 0.28), 3)
    else:
        calibrated_p = round(mean_p, 3)

    # Default operational decision thresholds (UI lets user slide thresholds live)
    if (not tier0["passed"]) or vetos:
        decision = "Auto-Reject"
    elif calibrated_p >= 0.85 and disagreement <= 0.16 and not tier0["soft_warned"]:
        decision = "Auto-Approve"
    elif calibrated_p < 0.45:
        decision = "Auto-Reject"
    else:
        decision = "Human Review"

    return {
        "dimensions": dimensions,
        "passed_checks": passed_checks,
        "total_checks": total_checks,
        "naive_weighted_score": weighted_score,
        "vetos": vetos,
        "forbidden_hits": forbidden_hits,
        "has_cta": bool(has_cta),
        "judge_panel_probs": judge_probs,
        "judge_disagreement": round(disagreement, 3),
        "p_publish_ready": calibrated_p,
        "decision_default": decision,
    }
