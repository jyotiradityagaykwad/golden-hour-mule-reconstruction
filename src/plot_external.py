"""Generate Fig. 8 (external public benchmark validation) from saved JSON results."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def generate_fig8(
    paysim_json: Path = Path("outputs/external/paysim_results.json"),
    ibm_json: Path = Path("outputs/external/ibm_aml_results.json"),
    out_dir: Path = Path("outputs/v2/figures"),
) -> None:
    ps = json.loads(paysim_json.read_text(encoding="utf-8"))
    ibm = json.loads(ibm_json.read_text(encoding="utf-8"))

    models = ["HGB_Flat", "HGB_Full", "RF_Full"]
    labels = ["HGB_Flat\n(single-row)", "HGB_Full\n(graph-temp.)", "RF_Full\n(graph-temp.)"]

    ps_roc = [ps["models"][m]["roc_auc"] for m in models]
    ibm_roc = [ibm["models"][m]["roc_auc"] for m in models]

    ps_prev = ps["split"].get("test_prevalence") or (ps["split"]["test_pos"] / ps["split"]["test_n"])
    ibm_prev = ibm["split"].get("test_prevalence") or (ibm["split"]["test_pos"] / ibm["split"]["test_n"])
    ps_lift = [
        ps["models"][m].get("pr_auc_lift_vs_prevalence") or (ps["models"][m]["pr_auc"] / ps_prev)
        for m in models
    ]
    ibm_lift = [
        ibm["models"][m].get("pr_auc_lift_vs_prevalence") or (ibm["models"][m]["pr_auc"] / ibm_prev)
        for m in models
    ]

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10.0,
            "axes.titlesize": 11.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.5,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "grid.linestyle": "--",
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )

    x = np.arange(len(models))
    w = 0.36
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.4, 4.4))

    b1 = ax1.bar(x - w / 2, ps_roc, width=w, color="#0284c7", label="PaySim (500k slice)")
    b2 = ax1.bar(x + w / 2, ibm_roc, width=w, color="#f97316", label="IBM AML HI-Small (500k)")
    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, h + 0.015, f"{h:.3f}", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels)
    ax1.set_ylabel("ROC-AUC")
    ax1.set_ylim(0, 1.08)
    ax1.set_title("External Public Benchmarks: ROC-AUC")
    ax1.legend(loc="upper left", fontsize=8.6, frameon=True)

    b3 = ax2.bar(x - w / 2, ps_lift, width=w, color="#0284c7", label=f"PaySim (base={ps_prev:.5f})")
    b4 = ax2.bar(x + w / 2, ibm_lift, width=w, color="#f97316", label=f"IBM AML (base={ibm_prev:.5f})")
    ax2.axhline(1.0, color="#64748b", linestyle="--", linewidth=1.3, label="Random baseline (1.0x)")
    from decimal import Decimal, ROUND_HALF_UP

    def _fmt_lift(val: float) -> str:
        return f"{Decimal(str(val)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP)}x"

    ymax = max(max(ps_lift), max(ibm_lift), 2.0) * 1.42
    for bars in (b3, b4):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + ymax * 0.02, _fmt_lift(h), ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels)
    ax2.set_ylabel("PR-AUC Lift vs. Random Baseline (x)")
    ax2.set_ylim(0, ymax)
    ax2.set_title("Extreme-Imbalance PR-AUC Lift")
    ax2.legend(loc="upper right", fontsize=8.3, frameon=True)

    fig.tight_layout()
    out_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_dir / "fig8_external_validation.png", dpi=300, bbox_inches="tight")
    fig.savefig(out_dir / "fig8_external_validation.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {out_dir / 'fig8_external_validation.png'} and .pdf")


if __name__ == "__main__":
    generate_fig8()
