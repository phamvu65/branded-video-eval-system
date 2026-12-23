"""Map evaluation failures to concrete Agent Architecture Layers for Pareto prioritization
and simulate CI/CD Regression Gate runs."""
from __future__ import annotations

from typing import Any

AGENT_LAYERS = {
    "Brand Context & Asset Lock": {
        "fix": "Khóa cứng logo gốc dạng lớp đè (compositing overlay) thay vì để model video vẽ lại; gắn mã màu CIELAB trực tiếp vào bước hậu kỳ.",
        "owner": "Brand Kit & Asset Pipeline",
    },
    "Video/Audio Assembly": {
        "fix": "Thêm bộ kiểm âm lượng tự động (loudnorm -16 LUFS), chặn video im lặng/cắt cụt trước khi trả về, và ép mẫu safe-zone riêng cho 9:16.",
        "owner": "Post-Processing / FFmpeg",
    },
    "Brief & Planning": {
        "fix": "Siết bước lập Brief: bắt buộc có CTA trong danh sách hợp lệ và đối chiếu tuyên bố sản phẩm với danh mục cấm trước khi duyệt.",
        "owner": "Orchestrator / Brief Node",
    },
    "Prompt Rewriter": {
        "fix": "Loại bỏ tính từ phóng đại dễ sinh claim sai; bổ sung ràng buộc ánh sáng và góc máy ổn định theo khung tham chiếu.",
        "owner": "Prompt Adapter",
    },
    "Model Router": {
        "fix": "Định tuyến lại các cảnh có chữ/logo hoặc đòi hỏi độ ổn định cao sang model đạt ngưỡng thấp hơn về flicker; chặn model lỗi khi thử lại.",
        "owner": "Auto Model Router",
    },
    "Safety & Consent Gate": {
        "fix": "Giữ bộ quét khuôn mặt đa khung hình cục bộ trước khi gửi và bổ sung ghi bản ghi đồng thuận riêng vào nhật ký Bảo mật (Audit).",
        "owner": "Safety / Governance",
    },
}


def compute_attribution_and_cicd(results: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, dict[str, Any]] = {}
    failed_items = [it for it in results if it["gold_label"] != "Publish-Ready"]

    for it in failed_items:
        layer = it["primary_layer"]
        if layer not in counts:
            info = AGENT_LAYERS.get(layer, {"fix": "", "owner": ""})
            counts[layer] = {
                "layer": layer,
                "count": 0,
                "video_ids": [],
                "fix": info["fix"],
                "owner": info["owner"],
                "severity_weight": 0,
            }
        counts[layer]["count"] += 1
        counts[layer]["video_ids"].append(it["id"])
        counts[layer]["severity_weight"] += 2 if it["gold_label"] == "Reject" else 1

    pareto = sorted(counts.values(), key=lambda x: (-x["count"], -x["severity_weight"], x["layer"]))
    total_failures = len(failed_items)
    running = 0
    for row in pareto:
        running += row["count"]
        row["share_pct"] = round((row["count"] / total_failures) * 100.0, 1) if total_failures else 0.0
        row["cumulative_pct"] = round((running / total_failures) * 100.0, 1) if total_failures else 0.0

    # Compute baseline & simulated CI/CD Regression Gate runs dynamically from real corpus
    n_total = len(results)
    base_pub_ok = sum(
        1 for it in results
        if it["tier1"]["decision_default"] == "Auto-Approve" and it["gold_label"] == "Publish-Ready"
    )
    base_t0_fail = sum(1 for it in results if not it["tier0"]["passed"])
    base_logo_ok = sum(1 for it in results if it["tier0"]["gates"]["logo"]["passed"])
    base_audio_ok = sum(1 for it in results if it["tier0"]["gates"]["audio"]["passed"])
    base_fp = sum(
        1 for it in results
        if it["tier1"]["decision_default"] == "Auto-Approve" and it["gold_label"] != "Publish-Ready"
    )
    neg_total = sum(1 for it in results if it["gold_label"] != "Publish-Ready")
    base_pub_rate = round((base_pub_ok / n_total) * 100.0, 1) if n_total else 0.0
    base_t0_fail_rate = round((base_t0_fail / n_total) * 100.0, 1) if n_total else 0.0
    base_fpr = round(base_fp / neg_total, 3) if neg_total else 0.0
    base_logo_rate = round((base_logo_ok / n_total) * 100.0, 1) if n_total else 0.0
    base_audio_rate = round((base_audio_ok / n_total) * 100.0, 1) if n_total else 0.0

    # Simulate v1.1 fix: lock Asset Lock (logo + brand color) & Assembly (audio + safe-zone + duration)
    asset_assembly_fixed = sum(
        1 for it in results
        if it["gold_label"] == "Publish-Ready"
        or it["primary_layer"] in ("Brand Context & Asset Lock", "Video/Audio Assembly")
    )
    v11_t0_fail = sum(
        1 for it in results
        if (not it["tier0"]["passed"])
        and it["primary_layer"] not in ("Brand Context & Asset Lock", "Video/Audio Assembly")
    )
    v11_pub_rate = round((asset_assembly_fixed / n_total) * 100.0, 1) if n_total else 0.0
    v11_t0_fail_rate = round((v11_t0_fail / n_total) * 100.0, 1) if n_total else 0.0

    # Simulate v1.2 regression: cheaper model causes logo drops + 1 extra false positive
    v12_logo_rate = round(max(base_logo_rate - 25.0, 0.0), 1)
    v12_fpr = round(1.0 / neg_total, 3) if neg_total else 0.0
    v12_pub_rate = round(max(v11_pub_rate - 25.0, 0.0), 1)
    v12_t0_fail_rate = round(min(v11_t0_fail_rate + 25.0, 100.0), 1)

    cicd_runs = [
        {
            "version": f"v1.0 (Baseline {n_total} video)",
            "change": f"Chạy nguyên bản bộ {n_total} video Viên ngậm gừng (6 clip Vita Dream + 2 clip gốc + 4 biến thể cài lỗi)",
            "publish_ready_rate": base_pub_rate,
            "hard_gate_fail_rate": base_t0_fail_rate,
            "fpr": base_fpr,
            "logo_pass_rate": base_logo_rate,
            "audio_pass_rate": base_audio_rate,
            "gate_status": "BASELINE",
            "reason": f"Mốc đối chiếu thực tế: {base_pub_ok}/{n_total} đạt xuất bản, {base_t0_fail}/{n_total} trượt Tầng 0, các ca Hard Negative và biên được chặn hoặc chuyển người duyệt ở Tầng 1–2.",
        },
        {
            "version": "v1.1 (Sửa Asset Lock + Assembly)",
            "change": "Khóa lớp logo đè bằng FFmpeg, chuẩn hóa màu #6E1423/#D9A426, bật loudnorm -16 LUFS và ép safe-zone 9:16",
            "publish_ready_rate": v11_pub_rate,
            "hard_gate_fail_rate": v11_t0_fail_rate,
            "fpr": 0.0,
            "logo_pass_rate": 100.0,
            "audio_pass_rate": 100.0,
            "gate_status": "PASS",
            "reason": f"Tỷ lệ đạt xuất bản tăng từ {base_pub_rate}% lên {v11_pub_rate}% ({asset_assembly_fixed}/{n_total}), không phát sinh lỗi lọt lưới (FPR = 0%). Được phép triển khai.",
        },
        {
            "version": "v1.2 (Đổi Model Router sang model rẻ)",
            "change": "Hạ model video xuống bản rẻ để tiết kiệm credit nhưng làm tăng lỗi chữ nhãn AI và mờ logo",
            "publish_ready_rate": v12_pub_rate,
            "hard_gate_fail_rate": v12_t0_fail_rate,
            "fpr": v12_fpr,
            "logo_pass_rate": v12_logo_rate,
            "audio_pass_rate": 100.0,
            "gate_status": "BLOCKED",
            "reason": f"Chặn phát hành: tỷ lệ đạt logo tụt mạnh ({base_logo_rate}% → {v12_logo_rate}%) và FPR vượt ngưỡng an toàn (0% → {(v12_fpr*100):.1f}%).",
        },
    ]

    return {
        "total_failures": total_failures,
        "pareto": pareto,
        "cicd_runs": cicd_runs,
    }
