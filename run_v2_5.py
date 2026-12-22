"""Run v2.5.0 hardened 10-seed evaluation suite and write outputs/v2_5/."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 4))

from src.eval_v2_5 import run_v25_suite

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "outputs" / "v2_5"


def _f(stat: dict, pct: bool = False) -> str:
    if pct:
        return f"{stat['mean']:.2f} ± {stat['std']:.2f}% [{stat['ci95_lo']:.2f}, {stat['ci95_hi']:.2f}]"
    return f"{stat['mean']:.3f} ± {stat['std']:.3f} [{stat['ci95_lo']:.3f}, {stat['ci95_hi']:.3f}]"


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Running v2.5.0 hardened 10-seed suite...")
    res = run_v25_suite(seeds=tuple(range(42, 52)))
    (OUT_DIR / "metrics_v2_5.json").write_text(json.dumps(res, indent=2), encoding="utf-8")

    diag = res["diagnostics"]
    md = [
        "# v2.5.0 Hardened Simulator & Fair Evaluation Summary (10 Seeds `42–51`)",
        "",
        "> **Simulator Fixes vs. v2.0.0:** `EXT_*` cash-out accounts now receive realistic benign settlement traffic "
        f"(mean `{diag['mean_ext_benign_inflows_per_seed']:.1f}` benign inflows/seed; cash-out edges are "
        f"`{diag['mean_cashout_share_of_fraud_edges_pct']:.2f}%` of fraud edges). Hardened overlap adds `30%` slow "
        "layering (`1–4h` dwell), `50%` split cash-outs, and `35%` active user/student accounts in the mule pool.",
        "",
        "## 1. Hardened Standard World — 4-Way Feature Ablation (10 Seeds, 95% Bootstrap CI)",
        "",
        "| Model | PR-AUC [95% CI] | ROC-AUC [95% CI] | Recall @ 0.1% FPR [95% CI] |",
        "| :--- | :---: | :---: | :---: |",
    ]
    for k in ("RuleHeuristic", "HGB_Flat", "HGB_FlatTemp", "HGB_FlatGraph", "HGB_Full", "RF_Full"):
        r = res["hardened_std_4way_ablation"][k]
        md.append(f"| `{k}` | {_f(r['pr_auc'])} | {_f(r['roc_auc'])} | {_f(r['rec_fpr01'])} |")

    md.extend([
        "",
        "## 2. Strict No-Cashout-Edge Retrain (`is_cashout == 1` dropped from Train, Val & Test)",
        "",
        "| Model | PR-AUC [95% CI] | ROC-AUC [95% CI] | Recall @ 0.1% FPR [95% CI] |",
        "| :--- | :---: | :---: | :---: |",
    ])
    for k in ("HGB_Flat", "HGB_Full", "RF_Full"):
        r = res["no_cashout_edge_retrain"][k]
        md.append(f"| `{k}` | {_f(r['pr_auc'])} | {_f(r['roc_auc'])} | {_f(r['rec_fpr01'])} |")

    md.extend([
        "",
        "## 3. Hardened Disjoint Synthetic OOD World (10 Seeds)",
        "",
        "| Model | PR-AUC [95% CI] | ROC-AUC [95% CI] | Recall @ 0.1% FPR [95% CI] |",
        "| :--- | :---: | :---: | :---: |",
    ])
    for k in ("RuleHeuristic", "HGB_Flat", "HGB_Full", "RF_Full"):
        r = res["hardened_ood"][k]
        md.append(f"| `{k}` | {_f(r['pr_auc'])} | {_f(r['roc_auc'])} | {_f(r['rec_fpr01'])} |")

    md.extend([
        "",
        "## 4. Fair Same-Timing Policy Comparison @ 0.1% Val FPR (vs. Delayed Blanket Reference)",
        "",
        "| Policy | Value Saved % | Sinks Frozen % | Precision | False Alerts/Day | INR Wrongly Held/Day | Benign Acct FPR % | Median Delay (s) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for label, key in (
        ("RuleHeuristic (Real-Time)", "RuleHeuristic_RT"),
        ("HGB_Full Binary (Real-Time)", "HGB_Full_Binary_RT"),
        ("HGB_Full Smart 3-Role (Real-Time)", "HGB_Full_Smart_RT"),
    ):
        p = res["fair_policy_comparison_at_fpr01"][key]
        md.append(
            f"| {label} | {p['value_saved_pct']['mean']:.2f} ± {p['value_saved_pct']['std']:.2f}% | "
            f"{p['sinks_frozen_pct']['mean']:.2f}% | {p['precision']['mean']:.3f} | "
            f"{p['false_alerts_per_day']['mean']:.1f} | ₹{p['inr_wrongly_held_per_day']['mean']:,.0f} | "
            f"{p['benign_acct_fpr_pct']['mean']:.2f}% | {p['median_detect_delay_s']['mean']:.0f}s |"
        )
    for d in ("15", "30", "60", "180"):
        b = res["delayed_blanket_retention_pct"][d]
        md.append(f"| Blanket Freeze (Delayed `{d} min`) | {b['mean']:.2f} ± {b['std']:.2f}% | 100.00% | — | — | — | — | `{d} min` |")

    md.extend([
        "",
        "## 5. Cross-Bank Blind-Silo Sensitivity (Seeds `42–44`, `HGB_Full`)",
        "",
        "| Hidden Cross-Bank Edges | PR-AUC [95% CI] | ROC-AUC [95% CI] |",
        "| :--- | :---: | :---: |",
    ])
    for k, v in res["cross_bank_blind_silo_sensitivity"].items():
        md.append(f"| `{k}` | {_f(v['pr_auc'])} | {_f(v['roc_auc'])} |")

    (OUT_DIR / "summary_v2_5.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n=== v2.5.0 SUMMARY COMPLETE ===")
    print((OUT_DIR / "summary_v2_5.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
