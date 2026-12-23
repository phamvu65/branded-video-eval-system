"""Run the full 3-tier branded video eval pipeline and emit data/eval_results.json."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from attribution import compute_attribution_and_cicd
from tier0_gates import run_tier0
from tier1_rubric import evaluate_tier1
from validation import run_validation


def main() -> None:
    brand_kit = json.loads((ROOT / "data" / "brand_kit.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "data" / "manifest.json").read_text(encoding="utf-8"))
    logo_path = ROOT / "data" / "logo_template.png"

    results = []
    for meta in manifest:
        vid_path = ROOT / "assets" / "videos" / meta["filename"]
        tier0 = run_tier0(
            video_path=vid_path,
            logo_template_path=logo_path,
            brand_kit=brand_kit,
            consent_verified=meta.get("consent_verified", False),
        )
        tier1 = evaluate_tier1(meta=meta, tier0=tier0, brand_kit=brand_kit)
        item = {
            **meta,
            "tier0": tier0,
            "tier1": tier1,
        }
        results.append(item)
        print(
            f"{meta['id']} | Gold={meta['gold_label']:13s} | T0={'PASS' if tier0['passed'] else 'FAIL':4s} "
            f"| HardFail={tier0['hard_failed']} | Warn={tier0['soft_warned']} "
            f"| p={tier1['p_publish_ready']:.2f} | Dec={tier1['decision_default']}"
        )

    validation = run_validation(results)
    attribution = compute_attribution_and_cicd(results)

    # Exact credits spent in AN-Lab:
    # 4638.1626 + 4513.83048 + 6032.64576 + 3832.65672 (4x Hailuo 3 Max redraw)
    # + 3838.24584 + 3829.65288 (2x Hailuo 3 Max text-free B-roll)
    # + 1099.0 (1x 4s Veo 3.1 Lite) = 27,784.19
    dream_credits_used = 27784

    payload = {
        "brand_kit": brand_kit,
        "summary": {
            "total_videos": len(results),
            "gold_publish_ready": sum(1 for r in results if r["gold_label"] == "Publish-Ready"),
            "gold_needs_edit": sum(1 for r in results if r["gold_label"] == "Needs-Edit"),
            "gold_reject": sum(1 for r in results if r["gold_label"] == "Reject"),
            "tier0_passed": sum(1 for r in results if r["tier0"]["passed"]),
            "dream_credits_used": dream_credits_used,
            "dream_credit_cap": 30000,
            "source_clips": "6 video 15s thật (Hailuo 3 Max 480p: 4 vẽ lại bao bì + 2 B-roll không chữ) + 1 video 4s thật (Veo 3.1 Lite 720p) + 3 clip gốc thư mục Viên ngậm gừng (VD13, vd7, VD31, VD18) + biến thể Hybrid & cài lỗi",
        },
        "validation": validation,
        "attribution": attribution,
        "videos": results,
    }

    out_path = ROOT / "data" / "eval_results.json"
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nWrote {out_path}")
    print(
        f"Perturbation Sanity: {validation['perturbation_sanity']['passed']}/"
        f"{validation['perturbation_sanity']['total']} ({validation['perturbation_sanity']['rate_pct']}%)"
    )
    print(f"IAA Krippendorff alpha={validation['human_iaa']['krippendorff_alpha']} | AI vs Human kappa={validation['ai_vs_human_kappa']}")
    print(f"Default FPR={validation['default_confusion']['fpr']} | Tier-0-only FPR={validation['tier0_only_fpr']}")


if __name__ == "__main__":
    main()
