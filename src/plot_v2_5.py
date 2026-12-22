"""
Publication Figures for Hardened v2.5.0 Benchmark (300 DPI PNG + Vector PDF)
=============================================================================
Generates from verified `outputs/v2_5/metrics_v2_5.json`:
  - fig9_v25_4way_ablation.{pdf,png}
  - fig10_v25_fair_policy.{pdf,png}
  - fig11_v25_xbank_sensitivity.{pdf,png}
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
METRICS_PATH = ROOT / "outputs" / "v2_5" / "metrics_v2_5.json"
FIG_DIR = ROOT / "outputs" / "v2_5" / "figures"


def _err(stat: dict):
    m = float(stat["mean"])
    lo = max(0.0, m - float(stat["ci95_lo"]))
    hi = max(0.0, float(stat["ci95_hi"]) - m)
    return m, lo, hi


def main() -> None:
    data = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
    })

    # Fig 9: 4-Way Feature Ablation + Strict No-Cashout-Edge Retrain
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.2), gridspec_kw={"width_ratios": [1.55, 1.0]})

    ab_keys = ["RuleHeuristic", "HGB_Flat", "HGB_FlatGraph", "HGB_FlatTemp", "RF_Full", "HGB_Full"]
    ab_labels = ["Rule\nHeuristic", "HGB\nFlat", "HGB\nFlat+Graph", "HGB\nFlat+Temp", "RF\nFull", "HGB\nFull"]
    ab_colors = ["#94a3b8", "#64748b", "#0ea5e9", "#0284c7", "#f97316", "#10b981"]
    means, los, his = zip(*[_err(data["hardened_std_4way_ablation"][k]["pr_auc"]) for k in ab_keys])
    x = np.arange(len(ab_keys))
    bars = ax1.bar(x, means, yerr=[los, his], capsize=3.5, color=ab_colors, width=0.62)
    for b, m, h in zip(bars, means, his):
        ax1.text(b.get_x() + b.get_width() / 2, m + h + 0.02, f"{m:.3f}", ha="center", va="bottom", fontsize=8.2, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(ab_labels, fontsize=8.3)
    ax1.set_ylim(0, 1.08)
    ax1.set_ylabel("PR-AUC (10 Seeds, 95% Bootstrap CI)")
    ax1.set_title("(a) Hardened World: 4-Way Feature Ablation")

    nc_keys = ["HGB_Flat", "RF_Full", "HGB_Full"]
    nc_labels = ["HGB\nFlat", "RF\nFull", "HGB\nFull"]
    nc_colors = ["#64748b", "#f97316", "#10b981"]
    nm, nlo, nhi = zip(*[_err(data["no_cashout_edge_retrain"][k]["pr_auc"]) for k in nc_keys])
    x2 = np.arange(len(nc_keys))
    bars2 = ax2.bar(x2, nm, yerr=[nlo, nhi], capsize=3.5, color=nc_colors, width=0.56)
    for b, m, h in zip(bars2, nm, nhi):
        ax2.text(b.get_x() + b.get_width() / 2, m + h + 0.02, f"{m:.3f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(nc_labels, fontsize=8.6)
    ax2.set_ylim(0, 1.08)
    ax2.set_title("(b) No-Cashout-Edge Retrain")

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig9_v25_4way_ablation.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG_DIR / "fig9_v25_4way_ablation.pdf", bbox_inches="tight")
    plt.close(fig)

    # Fig 10: Fair Same-Timing Policy Trade-Off (Value Saved % vs Innocent Sinks Frozen %)
    fp = data["fair_policy_comparison_at_fpr01"]
    bl = data["delayed_blanket_retention_pct"]
    labels = ["Rule\n(RT)", "HGB Binary\n(RT)", "HGB Smart\n(RT)", "Blanket\n(15m)", "Blanket\n(30m)", "Blanket\n(60m)", "Blanket\n(180m)"]
    saved = [
        fp["RuleHeuristic_RT"]["value_saved_pct"]["mean"],
        fp["HGB_Full_Binary_RT"]["value_saved_pct"]["mean"],
        fp["HGB_Full_Smart_RT"]["value_saved_pct"]["mean"],
        bl["15"]["mean"],
        bl["30"]["mean"],
        bl["60"]["mean"],
        bl["180"]["mean"],
    ]
    sinks = [
        fp["RuleHeuristic_RT"]["sinks_frozen_pct"]["mean"],
        fp["HGB_Full_Binary_RT"]["sinks_frozen_pct"]["mean"],
        fp["HGB_Full_Smart_RT"]["sinks_frozen_pct"]["mean"],
        100.0, 100.0, 100.0, 100.0,
    ]
    xp = np.arange(len(labels))
    w = 0.37
    fig, ax = plt.subplots(figsize=(8.6, 4.4))
    b_s = ax.bar(xp - w / 2, saved, width=w, color="#10b981", label="Fraud Exit Value Saved (%)")
    b_f = ax.bar(xp + w / 2, sinks, width=w, color="#ef4444", label="Innocent Sinks Frozen (%)")
    for b in b_s:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.8, f"{b.get_height():.1f}%", ha="center", va="bottom", fontsize=7.6)
    for b in b_f:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.8, f"{b.get_height():.1f}%", ha="center", va="bottom", fontsize=7.6)
    ax.set_xticks(xp)
    ax.set_xticklabels(labels, fontsize=8.4)
    ax.set_ylim(0, 118)
    ax.set_ylabel("Percentage (%)")
    ax.set_title("Fair Same-Timing Real-Time Policies vs. Delayed Blanket Freeze (v2.5.0, 10 Seeds)")
    ax.legend(loc="upper left", ncol=2, frameon=True, fontsize=8.6)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig10_v25_fair_policy.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG_DIR / "fig10_v25_fair_policy.pdf", bbox_inches="tight")
    plt.close(fig)

    # Fig 11: Cross-Bank Blind-Silo Visibility Sensitivity
    xb = data["cross_bank_blind_silo_sensitivity"]
    drops = [0, 30, 50]
    keys = ["drop_0pct_xbank", "drop_30pct_xbank", "drop_50pct_xbank"]
    pr_m, pr_lo, pr_hi = zip(*[_err(xb[k]["pr_auc"]) for k in keys])
    rc_m, rc_lo, rc_hi = zip(*[_err(xb[k]["roc_auc"]) for k in keys])
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    ax.errorbar(drops, pr_m, yerr=[pr_lo, pr_hi], fmt="-o", color="#0284c7", linewidth=2.2, capsize=4.5, label="PR-AUC (95% CI)")
    ax.errorbar(drops, rc_m, yerr=[rc_lo, rc_hi], fmt="--s", color="#10b981", linewidth=2.0, capsize=4.5, label="ROC-AUC (95% CI)")
    for d, pm, hi in zip(drops, pr_m, pr_hi):
        ax.annotate(f"{pm:.3f}", (d, pm + hi), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=8.4, color="#0284c7", fontweight="bold")
    ax.set_xticks(drops)
    ax.set_xticklabels(["0%\n(Full View)", "30%\nHidden", "50%\nHidden"])
    ax.set_ylim(0.55, 1.05)
    ax.set_xlabel("Hidden Cross-Bank History Edges (%)")
    ax.set_ylabel("Score (Seeds 42–44)")
    ax.set_title("Cross-Bank Blind-Silo Sensitivity (HGB_Full, v2.5.0)")
    ax.legend(loc="lower left", frameon=True, fontsize=8.8)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig11_v25_xbank_sensitivity.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG_DIR / "fig11_v25_xbank_sensitivity.pdf", bbox_inches="tight")
    plt.close(fig)

    print("Generated fig9, fig10, fig11 in", FIG_DIR)


if __name__ == "__main__":
    main()
