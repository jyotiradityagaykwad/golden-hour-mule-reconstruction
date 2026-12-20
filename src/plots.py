"""
Publication-Grade Figures (300 DPI PNG + Vector PDF)
======================================================
Generates 5 clean, IEEE/Springer-ready figures directly from measured metrics:
  1. fig1_pr_curves.png       : Precision-Recall curves (Flat vs Graph-Temporal)
  2. fig2_ablation_bar.png    : Feature Ablation (Flat → +Temp → +Graph → Full) on Std & OOD
  3. fig3_policy_compare.png  : Golden-Hour Value Saved (%) vs Innocent Sinks Fully Frozen (%)
  4. fig4_shapley_case.png    : Local Shapley Reason-Code Waterfall for a real flagged hop
  5. fig5_tradeoff_curve.png  : Smart-Freeze Threshold Tradeoff (Value Saved vs Benign FPR)
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import average_precision_score, precision_recall_curve

# Clean IEEE-like publication styling
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10.5,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.labelsize": 11,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linestyle": "--",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    }
)


def _save(fig, out_dir: Path, name: str):
    fig.tight_layout()
    fig.savefig(out_dir / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(out_dir / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def plot_all_figures(summary: dict, artifacts: dict, shap_sample: dict, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    y_test = artifacts["test_df"]["is_fraud_edge"].to_numpy()
    y_ood = artifacts["ood_test_df"]["is_fraud_edge"].to_numpy()

    # ── Fig 1: Precision-Recall Curves ──
    fig, ax = plt.subplots(figsize=(6.8, 4.6))
    for label, y, p, col, ls in [
        ("HGB — Flat (Single-Row, Std)", y_test, artifacts["flat_probs_std"], "#64748b", "--"),
        ("HGB — Full Graph-Temporal (Std)", y_test, artifacts["full_probs_std"], "#0284c7", "-"),
        ("HGB — Full Graph-Temporal (OOD Stealth)", y_ood, artifacts["full_probs_ood"], "#dc2626", "-."),
    ]:
        prec, rec, _ = precision_recall_curve(y, p)
        ap = average_precision_score(y, p)
        ax.plot(rec, prec, color=col, linestyle=ls, linewidth=2.2, label=f"{label} (AP={ap:.3f})")
    ax.set_xlabel("Recall (Fraud Edges Caught)")
    ax.set_ylabel("Precision")
    ax.set_title("Precision-Recall: Blind Silo (Flat) vs. Graph-Temporal Engine")
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, 1.04)
    ax.legend(loc="lower left", fontsize=8.8, frameon=True)
    _save(fig, out_dir, "fig1_pr_curves")

    # ── Fig 2: Ablation Study (PR-AUC Std vs Adaptive OOD) ──
    hgb_rows = [r for r in summary["models"] if r["model"] == "HGB"]
    order = ["Flat", "Flat+Temporal", "Flat+Graph", "Full (Flat+Temporal+Graph)"]
    hgb_rows = sorted(hgb_rows, key=lambda r: order.index(r["features"]))
    labels = ["Flat\n(8 feats)", "Flat +\nTemporal", "Flat +\nGraph", "Full\n(All 30)"]
    std_ap = [r["std"]["pr_auc"] for r in hgb_rows]
    ood_ap = [r["ood_adaptive"]["pr_auc"] for r in hgb_rows]

    x = np.arange(len(labels))
    w = 0.36
    fig, ax = plt.subplots(figsize=(6.8, 4.5))
    b1 = ax.bar(x - w / 2, std_ap, width=w, color="#0284c7", label="Standard Test (Days 25–30)")
    b2 = ax.bar(x + w / 2, ood_ap, width=w, color="#f97316", label="Adaptive Stealth OOD Test")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.015, f"{h:.3f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("PR-AUC (Average Precision)")
    ax.set_ylim(0, 1.22)
    ax.set_title("Feature-Family Ablation (HGB Classifier)")
    ax.legend(loc="upper center", ncol=2, fontsize=8.8, frameon=True)
    _save(fig, out_dir, "fig2_ablation_bar")

    # ── Fig 3: Operational Impact — Value Saved vs Innocent Sinks Frozen ──
    p_std = summary["policies_std"]
    keys = ["blanket_2hop", "flat_binary", "gt_binary", "gt_smart_3role"]
    names = ["Blanket 2-Hop\n(Late 3h)", "Flat ML\n(Binary)", "Graph-Temp.\n(Binary)", "Proposed:\n3-Role Smart"]
    saved = [p_std[k]["golden_hour_value_saved_pct"] for k in keys]
    frozen = [p_std[k]["innocent_sinks_fully_frozen_pct"] for k in keys]

    x = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(7.2, 4.7))
    b1 = ax.bar(x - w / 2, saved, width=w, color="#10b981", label="Golden-Hour Value Saved (%) ↑")
    b2 = ax.bar(x + w / 2, frozen, width=w, color="#ef4444", label="Innocent Sinks Fully Frozen (%) ↓")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(bar.get_x() + bar.get_width() / 2, h + 1.8, f"{h:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels(names)
    ax.set_ylabel("Percentage (%)")
    ax.set_ylim(0, 128)
    ax.set_title("Operational Policy Comparison (Standard Test, Days 25–30)")
    ax.legend(loc="upper center", ncol=2, fontsize=8.6, frameon=True)
    _save(fig, out_dir, "fig3_policy_compare")

    # ── Fig 4: Local Shapley Reason Codes ──
    top = shap_sample["top_reasons"][:8][::-1]
    f_labels = [d["label"] for d in top]
    vals = [d["shapley_contribution"] for d in top]
    cols = ["#ef4444" if v >= 0 else "#0284c7" for v in vals]

    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    bars = ax.barh(f_labels, vals, color=cols, height=0.62)
    ax.axvline(0, color="#334155", linewidth=1.0)
    max_v = max(abs(v) for v in vals) if vals else 0.1
    ax.set_xlim(min(0, min(vals) - max_v * 0.18), max_v * 1.24)
    for bar, v in zip(bars, vals):
        pad = max_v * 0.02 if v >= 0 else -max_v * 0.02
        ha = "left" if v >= 0 else "right"
        ax.text(v + pad, bar.get_y() + bar.get_height() / 2, f"{v:+.3f}", va="center", ha=ha, fontsize=8.5, fontweight="bold")
    ax.set_xlabel("Local Shapley Contribution to Fraud Risk Score")
    ax.set_title(
        f"Explainable Reason Codes — {shap_sample['case_id']} / {shap_sample['tx_id']} "
        f"(Score: {shap_sample['pred_value']:.3f})"
    )
    _save(fig, out_dir, "fig4_shapley_case")

    # ── Fig 5: Threshold Tradeoff Curve (Value Saved vs Benign Account FPR) ──
    c_std = summary["tradeoff_curve_std"]
    c_ood = summary["tradeoff_curve_ood"]
    fig, ax = plt.subplots(figsize=(6.8, 4.5))
    ax.plot(
        [d["benign_acct_fpr_pct"] for d in c_std],
        [d["value_saved_pct"] for d in c_std],
        "-o", color="#0284c7", linewidth=2.2, markersize=4.5, label="Standard Test (3-Role Smart Freeze)",
    )
    ax.plot(
        [d["benign_acct_fpr_pct"] for d in c_ood],
        [d["value_saved_pct"] for d in c_ood],
        "--s", color="#dc2626", linewidth=2.0, markersize=4.5, label="Adaptive Stealth OOD Test",
    )
    ax.set_xlabel("Innocent Background Accounts Fully Frozen (%) ↓")
    ax.set_ylabel("Golden-Hour Stolen Value Saved (%) ↑")
    ax.set_title("Smart-Freeze Operating Curve Across Decision Thresholds")
    ax.set_ylim(0, 105)
    ax.legend(loc="lower right", fontsize=9)
    _save(fig, out_dir, "fig5_tradeoff_curve")
