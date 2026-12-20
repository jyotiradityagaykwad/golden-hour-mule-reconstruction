"""Run Revision v2 rigorous validation suite (5 seeds + Shifted Synthetic OOD + 5-seed LOTO + Paired Deltas + Sink-Guard Audit)."""

from __future__ import annotations

import json
import os
from pathlib import Path

# Silence benign Windows joblib/loky physical-core lookup warning
os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 4))

import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from src.eval_v2 import run_revision_v2

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "outputs" / "v2"
FIG_DIR = OUT_DIR / "figures"


def _fmt(stat: dict, pct: bool = False, ci: bool = False) -> str:
    if pct:
        base = f"{stat['mean']:.2f} ± {stat['std']:.2f}%"
        return f"{base} [{stat['ci95_lo']:.2f}, {stat['ci95_hi']:.2f}]" if ci else base
    base = f"{stat['mean']:.3f} ± {stat['std']:.3f}"
    return f"{base} [{stat['ci95_lo']:.3f}, {stat['ci95_hi']:.3f}]" if ci else base


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    print("Running Revision v2 rigorous suite (5 seeds + Disjoint Synthetic OOD + 5-seed LOTO + Sink-Guard Audit)...")
    res = run_revision_v2(seeds=(42, 43, 44, 45, 46))
    (OUT_DIR / "metrics_v2.json").write_text(json.dumps(res, indent=2), encoding="utf-8")

    md = [
        "# Revision v2 Results Summary (5 Seeds `42–46`, Mean ± Std, Bounded Bootstrap 95% CI)",
        "",
        f"> **CI Method:** {res['ci_method']}  ",
        f"> **OOD Scope:** {res['ood_scope']}",
        "",
        "## 1. Standard Test — Fixed Validation-FPR Apples-to-Apples Comparison",
        "",
        "| Model | PR-AUC | ROC-AUC | Recall @ 0.1% FPR | Recall @ 0.5% FPR | Recall @ 1.0% FPR |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ]
    for name in ("RuleHeuristic", "LogReg_Flat", "RF_Flat", "HGB_Flat", "RF_Full", "HGB_Full"):
        r = res["std_multiseed"][name]
        md.append(
            f"| `{name}` | {_fmt(r['pr_auc'])} | {_fmt(r['roc_auc'])} | "
            f"{_fmt(r['rec_fpr01'])} | {_fmt(r['rec_fpr05'])} | {_fmt(r['rec_fpr10'])} |"
        )

    md.extend([
        "",
        "## 2. Disjoint Synthetic Shifted-OOD World (New Seed, Disjoint IDs, Skewed Banks, Stealth Fraud)",
        "",
        "| Model | PR-AUC | ROC-AUC | Recall @ 0.1% FPR | Recall @ 0.5% FPR | Recall @ 1.0% FPR |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ])
    for name in ("RuleHeuristic", "HGB_Flat", "RF_Full", "HGB_Full"):
        r = res["independent_ood_multiseed"][name]
        md.append(
            f"| `{name}` | {_fmt(r['pr_auc'])} | {_fmt(r['roc_auc'])} | "
            f"{_fmt(r['rec_fpr01'])} | {_fmt(r['rec_fpr05'])} | {_fmt(r['rec_fpr10'])} |"
        )

    md.extend([
        "",
        "## 3. Paired Per-Seed Improvement Deltas (Bootstrap 95% CI)",
        "",
        "| Setting | Comparison | Mean Δ ± Std | 95% Bootstrap CI |",
        "| :--- | :--- | :---: | :---: |",
    ])
    for k, v in res["paired_deltas_std"].items():
        md.append(f"| Standard | `{k}` | {v['mean']:+.4f} ± {v['std']:.4f} | [{v['ci95_lo']:+.4f}, {v['ci95_hi']:+.4f}] |")
    for k, v in res["paired_deltas_ood"].items():
        md.append(f"| Synthetic OOD | `{k}` | {v['mean']:+.4f} ± {v['std']:.4f} | [{v['ci95_lo']:+.4f}, {v['ci95_hi']:+.4f}] |")

    md.extend([
        "",
        "## 4. 5-Seed Leave-One-Fraud-Type-Out (LOTO) — Unseen Typology Generalization (`HGB_Full`)",
        "",
        "| Held-Out Unseen Typology | Mean Fraud Edges | ROC-AUC | PR-AUC (95% CI) | Recall @ 0.5 | Recall @ 0.8 |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
    ])
    for typo, v in res["loto_unseen_typology_multiseed"].items():
        md.append(
            f"| `{typo}` | {v['n_fraud_edges_mean']:.1f} | {_fmt(v['roc_auc'])} | "
            f"{_fmt(v['pr_auc'], ci=True)} | {_fmt(v['recall_at_05'])} | {_fmt(v['recall_at_08'])} |"
        )

    md.extend([
        "",
        "## 5. Timestamp-Only Blanket-Freeze Retention by Complaint Delay",
        "",
        "| Complaint Delay | Value Still On-Rail (%) [95% CI] | Innocent Sinks Frozen (%) |",
        "| :--- | :---: | :---: |",
    ])
    for d in ("15", "30", "60", "180"):
        md.append(f"| {d} min | {_fmt(res['blanket_retention_by_delay_min_std'][d], pct=True, ci=True)} | 100.00% |")

    ps = res["policy_std_at_fpr01"]
    po = res["policy_ood_at_fpr01"]
    md.extend([
        "",
        "## 6. Policy Outcomes @ 0.1% Validation FPR (5-Seed Mean ± Std [95% CI])",
        "",
        "| Setting | Binary Saved % | Smart Saved % | Binary Sinks Frozen % | Smart Sinks Frozen % | Case Detect % | Case Intercept % | Median Delay (s) [95% CI] |",
        "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
        f"| Standard | {_fmt(ps['binary_value_saved_pct'], True)} | {_fmt(ps['smart_value_saved_pct'], True, True)} | {_fmt(ps['binary_sinks_frozen_pct'], True)} | {_fmt(ps['smart_sinks_frozen_pct'], True)} | {_fmt(ps['case_detection_pct'], True)} | {_fmt(ps['case_interception_pct'], True)} | {ps['median_detect_delay_s']['mean']:.0f}s [{ps['median_detect_delay_s']['ci95_lo']:.0f}, {ps['median_detect_delay_s']['ci95_hi']:.0f}] |",
        f"| Synthetic OOD | {_fmt(po['binary_value_saved_pct'], True)} | {_fmt(po['smart_value_saved_pct'], True, True)} | {_fmt(po['binary_sinks_frozen_pct'], True)} | {_fmt(po['smart_sinks_frozen_pct'], True)} | {_fmt(po['case_detection_pct'], True)} | {_fmt(po['case_interception_pct'], True)} | {po['median_detect_delay_s']['mean']:.0f}s [{po['median_detect_delay_s']['ci95_lo']:.0f}, {po['median_detect_delay_s']['ci95_hi']:.0f}] |",
    ])

    md.extend([
        "",
        "## 7. Standalone Innocent-Sink Guard Audit (5 Seeds Across 3 Slices)",
        "",
        "| Setting | Slice | Valid Seeds | PR-AUC | Brier | Innocent Recall | Innocent Precision | Mule Leak Rate |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ])
    for tag, aud in (("Standard", res["sink_guard_audit_std_multiseed"]), ("Synthetic OOD", res["sink_guard_audit_ood_multiseed"])):
        for sl in ("overall", "fraud_adjacent_only", "low_history_le5_inflows"):
            sv = aud[sl]
            if sv["n_seeds_valid"] == 0:
                md.append(f"| {tag} | `{sl}` | 0 | — | — | — | — | — |")
            else:
                md.append(
                    f"| {tag} | `{sl}` | {sv['n_seeds_valid']} | {_fmt(sv['pr_auc'])} | {_fmt(sv['brier'])} | "
                    f"{_fmt(sv['innocent_recall'])} | {_fmt(sv['innocent_precision'])} | {_fmt(sv['mule_leak_rate'])} |"
                )

    md.extend([
        "",
        "## 8. Innocent-Sink Guard Threshold Sensitivity (Standard Test, 5 Seeds)",
        "",
        "| `sink_prob_thr` | Smart Value Saved (%) | Innocent Sinks Frozen (%) | Benign Acct Full-Freeze FPR (%) |",
        "| :---: | :---: | :---: | :---: |",
    ])
    for t in ("0.2", "0.35", "0.5", "0.65", "0.8"):
        row = res["sink_guard_threshold_sweep_std"][t]
        md.append(f"| {t} | {_fmt(row['value_saved_pct'], True)} | {_fmt(row['sinks_frozen_pct'], True)} | {_fmt(row['benign_fpr_pct'], True)} |")

    (OUT_DIR / "summary_v2.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # Save crisp publication plots (PNG 300 DPI + Vector PDF)
    plt.rcParams.update({"font.size": 10.5, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25})

    # Plot A: Blanket Delay Curve vs Smart Freeze (bounded bootstrap 95% CI bars)
    delays = [15, 30, 60, 180]
    b_means = np.array([res["blanket_retention_by_delay_min_std"][str(d)]["mean"] for d in delays])
    b_lo = b_means - np.array([res["blanket_retention_by_delay_min_std"][str(d)]["ci95_lo"] for d in delays])
    b_hi = np.array([res["blanket_retention_by_delay_min_std"][str(d)]["ci95_hi"] for d in delays]) - b_means
    fig, ax = plt.subplots(figsize=(6.8, 4.5))
    ax.errorbar(delays, b_means, yerr=[b_lo, b_hi], fmt="-o", color="#ef4444", linewidth=2.2, capsize=4.5,
                label="Post-Complaint Blanket Freeze (95% CI)")
    ax.axhline(ps["smart_value_saved_pct"]["mean"], color="#10b981", linestyle="--", linewidth=2.2,
               label=f"Proposed Real-Time Smart Freeze ({ps['smart_value_saved_pct']['mean']:.1f}%)")
    ax.set_xlabel("Victim Complaint Delay (Minutes After Initial Transfer)")
    ax.set_ylabel("Fraud Value Interceptable Before Exit (%)")
    ax.set_ylim(-2, 114)
    ax.set_title("Timestamp-Based Retention vs. Real-Time Smart Freeze (5 Seeds)")
    ax.legend(loc="center right", fontsize=8.8, frameon=True)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig6_v2_delay_retention.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG_DIR / "fig6_v2_delay_retention.pdf", bbox_inches="tight")
    plt.close(fig)

    # Plot B: 5-Seed LOTO PR-AUC & Recall@0.5 with std error bars
    typos = list(res["loto_unseen_typology_multiseed"].keys())
    t_ap = np.array([res["loto_unseen_typology_multiseed"][t]["pr_auc"]["mean"] for t in typos])
    t_ap_std = np.array([res["loto_unseen_typology_multiseed"][t]["pr_auc"]["std"] for t in typos])
    t_rec = np.array([res["loto_unseen_typology_multiseed"][t]["recall_at_05"]["mean"] for t in typos])
    t_rec_std = np.array([res["loto_unseen_typology_multiseed"][t]["recall_at_05"]["std"] for t in typos])
    x = np.arange(len(typos))
    fig, ax = plt.subplots(figsize=(7.8, 4.7))
    b1 = ax.bar(x - 0.19, t_ap, yerr=t_ap_std, capsize=3.5, width=0.38, color="#0284c7", label="Unseen Typology PR-AUC (± std)")
    b2 = ax.bar(x + 0.19, t_rec, yerr=t_rec_std, capsize=3.5, width=0.38, color="#f97316", label="Recall @ 0.5 (± std)")
    for bars, errs in ((b1, t_ap_std), (b2, t_rec_std)):
        for bar, e in zip(bars, errs):
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + e + 0.02, f"{h:.2f}", ha="center", va="bottom", fontsize=8.3, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels([t.replace("_", "\n") for t in typos])
    ax.set_ylim(0, 1.24)
    ax.set_ylabel("Score")
    ax.set_title("5-Seed Leave-One-Fraud-Type-Out (LOTO) Generalization (HGB_Full)")
    ax.legend(loc="upper center", ncol=2, fontsize=8.8, frameon=True)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig7_v2_loto_generalization.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG_DIR / "fig7_v2_loto_generalization.pdf", bbox_inches="tight")
    plt.close(fig)

    print("\n=== REVISION V2 FINAL SUMMARY DONE ===")
    print((OUT_DIR / "summary_v2.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
