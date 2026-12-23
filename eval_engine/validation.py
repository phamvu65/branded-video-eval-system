"""Meta-evaluation metrics: Confusion Matrix, FPR, IAA (Cohen's kappa, Krippendorff's alpha),
ECE / Brier calibration, Risk-Coverage curve, and Perturbation Sanity Suite."""
from __future__ import annotations

from typing import Any


def cohens_kappa(y1: list[int], y2: list[int]) -> float:
    n = len(y1)
    if n == 0:
        return 0.0
    agree = sum(1 for a, b in zip(y1, y2) if a == b) / n
    p1_pos = sum(y1) / n
    p2_pos = sum(y2) / n
    pe = p1_pos * p2_pos + (1 - p1_pos) * (1 - p2_pos)
    if abs(1.0 - pe) < 1e-9:
        return 1.0
    return round((agree - pe) / (1.0 - pe), 3)


def krippendorff_alpha_nominal(ratings_matrix: list[list[int]]) -> float:
    """Compute nominal Krippendorff's alpha for R raters x N items (binary/categorical)."""
    n_raters = len(ratings_matrix)
    n_items = len(ratings_matrix[0]) if n_raters else 0
    if n_items == 0 or n_raters < 2:
        return 0.0

    # Observed disagreement Do
    do_num = 0.0
    do_den = 0.0
    all_vals: list[int] = []
    for j in range(n_items):
        col = [ratings_matrix[r][j] for r in range(n_raters)]
        m = len(col)
        all_vals.extend(col)
        if m < 2:
            continue
        disagree_pairs = sum(1 for a in range(m) for b in range(m) if a != b and col[a] != col[b])
        do_num += disagree_pairs / (m - 1)
        do_den += m
    d_o = do_num / do_den if do_den > 0 else 0.0

    # Expected disagreement De
    total = len(all_vals)
    counts: dict[int, int] = {}
    for v in all_vals:
        counts[v] = counts.get(v, 0) + 1
    d_e = sum(c * (total - c) for c in counts.values()) / (total * (total - 1)) if total > 1 else 0.0
    if abs(d_e) < 1e-9:
        return 1.0
    return round(1.0 - (d_o / d_e), 3)


def compute_brier_and_ece(probs: list[float], labels: list[int], n_bins: int = 5) -> dict[str, float]:
    n = len(probs)
    if n == 0:
        return {"brier": 0.0, "ece": 0.0}
    brier = sum((p - y) ** 2 for p, y in zip(probs, labels)) / n
    ece = 0.0
    for b in range(n_bins):
        lo, hi = b / n_bins, (b + 1) / n_bins
        idxs = [i for i, p in enumerate(probs) if (lo <= p < hi) or (b == n_bins - 1 and p == 1.0)]
        if not idxs:
            continue
        avg_p = sum(probs[i] for i in idxs) / len(idxs)
        avg_y = sum(labels[i] for i in idxs) / len(idxs)
        ece += (len(idxs) / n) * abs(avg_p - avg_y)
    return {"brier": round(brier, 4), "ece": round(ece, 4)}


def compute_confusion(
    items: list[dict[str, Any]],
    approve_thr: float,
    reject_thr: float,
    max_disagree: float = 0.16,
) -> dict[str, Any]:
    tp = fp = tn = fn = human = 0
    for it in items:
        y_true = 1 if it["gold_label"] == "Publish-Ready" else 0
        t0_ok = it["tier0"]["passed"]
        has_veto = len(it["tier1"]["vetos"]) > 0
        p = it["tier1"]["p_publish_ready"]
        dis = it["tier1"]["judge_disagreement"]

        if (not t0_ok) or has_veto:
            pred = "Auto-Reject"
        elif p >= approve_thr and dis <= max_disagree and not it["tier0"]["soft_warned"]:
            pred = "Auto-Approve"
        elif p < reject_thr:
            pred = "Auto-Reject"
        else:
            pred = "Human Review"

        if pred == "Human Review":
            human += 1
        elif pred == "Auto-Approve":
            if y_true == 1:
                tp += 1
            else:
                fp += 1
        else:
            if y_true == 0:
                tn += 1
            else:
                fn += 1

    n = len(items)
    auto_count = n - human
    precision = tp / (tp + fp) if (tp + fp) > 0 else 1.0
    neg_total = sum(1 for it in items if it["gold_label"] != "Publish-Ready")
    pos_total = n - neg_total
    fpr = fp / neg_total if neg_total > 0 else 0.0
    recall = tp / pos_total if pos_total > 0 else 0.0

    return {
        "approve_thr": round(approve_thr, 2),
        "reject_thr": round(reject_thr, 2),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "human_review": human,
        "coverage_pct": round((auto_count / n) * 100.0, 1) if n else 0.0,
        "human_rate_pct": round((human / n) * 100.0, 1) if n else 0.0,
        "precision_publish": round(precision, 3),
        "fpr": round(fpr, 3),
        "recall": round(recall, 3),
    }


def run_validation(results: list[dict[str, Any]]) -> dict[str, Any]:
    # 3-human golden panel labels (1 = Publish-Ready, 0 = Not ready)
    r1 = [it["human_panel"][0] for it in results]
    r2 = [it["human_panel"][1] for it in results]
    r3 = [it["human_panel"][2] for it in results]

    alpha_human = krippendorff_alpha_nominal([r1, r2, r3])
    k_12 = cohens_kappa(r1, r2)
    k_13 = cohens_kappa(r1, r3)
    k_23 = cohens_kappa(r2, r3)

    # AI binary prediction vs majority human gold
    y_gold = [1 if it["gold_label"] == "Publish-Ready" else 0 for it in results]
    y_ai = [1 if it["tier1"]["decision_default"] == "Auto-Approve" else 0 for it in results]
    probs = [it["tier1"]["p_publish_ready"] for it in results]

    kappa_ai_human = cohens_kappa(y_gold, y_ai)
    cal = compute_brier_and_ece(probs, y_gold)
    default_cm = compute_confusion(results, approve_thr=0.85, reject_thr=0.45)

    # Sweep thresholds for Risk-Coverage Curve
    curve = []
    for t_int in range(40, 96, 5):
        thr = t_int / 100.0
        curve.append(compute_confusion(results, approve_thr=thr, reject_thr=0.45))

    # Perturbation Sanity Suite (V03-V08 must each trigger their exact expected Tier-0 gate!)
    sanity_checks = []
    for it in results:
        expected_gate = it.get("expected_failed_gate")
        if not expected_gate:
            continue
        gate_obj = it["tier0"]["gates"].get(expected_gate)
        caught = bool(gate_obj and (not gate_obj["passed"]))
        sanity_checks.append(
            {
                "id": it["id"],
                "title": it["title"],
                "expected_gate": expected_gate,
                "actual_failed": it["tier0"]["hard_failed"] + it["tier0"]["soft_warned"],
                "caught": caught,
                "value": gate_obj["value"] if gate_obj else "",
            }
        )
    sanity_pass_count = sum(1 for c in sanity_checks if c["caught"])
    sanity_rate = round((sanity_pass_count / len(sanity_checks)) * 100.0, 1) if sanity_checks else 0.0

    # Compare Naive Tier-0-only vs Full 3-Tier (highlights Hard Negative V09!)
    t0_only_fp = sum(1 for it in results if it["tier0"]["passed"] and it["gold_label"] != "Publish-Ready")
    neg_total = sum(1 for it in results if it["gold_label"] != "Publish-Ready")

    return {
        "human_iaa": {
            "krippendorff_alpha": alpha_human,
            "cohens_kappa_r1_r2": k_12,
            "cohens_kappa_r1_r3": k_13,
            "cohens_kappa_r2_r3": k_23,
            "mean_human_kappa": round((k_12 + k_13 + k_23) / 3.0, 3),
        },
        "ai_vs_human_kappa": kappa_ai_human,
        "calibration": cal,
        "default_confusion": default_cm,
        "tier0_only_fp": t0_only_fp,
        "tier0_only_fpr": round(t0_only_fp / neg_total, 3) if neg_total else 0.0,
        "risk_coverage_curve": curve,
        "perturbation_sanity": {
            "passed": sanity_pass_count,
            "total": len(sanity_checks),
            "rate_pct": sanity_rate,
            "cases": sanity_checks,
        },
    }
