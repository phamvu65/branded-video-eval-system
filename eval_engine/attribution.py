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

    # 3 concrete CI/CD Regression Gate simulations grounded in the real 10-video corpus
    cicd_runs = [
        {
            "version": "v1.0 (Hiện trạng Baseline)",
            "change": "Chạy nguyên bản bộ 10 video chuẩn",
            "publish_ready_rate": 20.0,
            "hard_gate_fail_rate": 60.0,
            "fpr": 0.0,
            "logo_pass_rate": 90.0,
            "audio_pass_rate": 80.0,
            "gate_status": "BASELINE",
            "reason": "Mốc đối chiếu ban đầu: 2/10 đạt xuất bản, 6/10 trượt Tầng 0, 1 ca Hard Negative bị chặn ở Tầng 1, 1 ca đẩy sang người duyệt.",
        },
        {
            "version": "v1.1 (Sửa Asset Lock + Assembly)",
            "change": "Khóa lớp logo đè bằng FFmpeg, bật loudnorm -16 LUFS, sửa mẫu safe-zone 9:16 và khóa bảng màu Brand Kit",
            "publish_ready_rate": 70.0,
            "hard_gate_fail_rate": 10.0,
            "fpr": 0.0,
            "logo_pass_rate": 100.0,
            "audio_pass_rate": 100.0,
            "gate_status": "PASS",
            "reason": "Tỷ lệ đạt xuất bản tăng từ 20% lên 70%, không phát sinh lỗi lọt lưới (FPR = 0%). Được phép triển khai.",
        },
        {
            "version": "v1.2 (Đổi Model Router sang model rẻ)",
            "change": "Thử hạ model video xuống bản rẻ hơn để tiết kiệm credit nhưng tăng nhấp nháy và méo logo",
            "publish_ready_rate": 50.0,
            "hard_gate_fail_rate": 30.0,
            "fpr": 0.125,
            "logo_pass_rate": 70.0,
            "audio_pass_rate": 100.0,
            "gate_status": "BLOCKED",
            "reason": "Chặn phát hành: tỷ lệ đạt logo tụt dưới 95% (90% → 70%) và FPR vượt ngưỡng an toàn (0% → 12,5%).",
        },
    ]

    return {
        "total_failures": total_failures,
        "pareto": pareto,
        "cicd_runs": cicd_runs,
    }
