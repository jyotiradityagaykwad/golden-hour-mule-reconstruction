"""
Fixed-Test-Set Cross-Bank Blind-Silo Evaluation (v3.3.0)
========================================================
Fixes an examiner-flagged subtlety in `eval_v2_5._cross_bank_blind_sensitivity`:
dropping cross-bank rows from the entire dataset before splitting also alters
the evaluated test set size and fraud base rate across drop fractions.

Here we hold `BANK_A`-visible test rows (`src_bank == "BANK_A" | dst_bank == "BANK_A"`)
100% FIXED and identical across all visibility levels, while hiding 0% / 30% / 50%
of OTHER banks' history edges (`src_bank != "BANK_A" & dst_bank != "BANK_A"`).

Writes outputs/v3_3/xbank_fixed_eval.{json,md}.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 4))

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.eval_v2 import bootstrap_ci95
from src.eval_v2_5 import generate_world_v25
from src.features import ALL_FEATURES, extract_temporal_edge_features


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    seeds = (42, 43, 44)
    out_dir = ROOT / "outputs" / "v3_3"
    out_dir.mkdir(parents=True, exist_ok=True)

    summary = {}
    for drop_frac in (0.0, 0.30, 0.50):
        pr_list, roc_list, n_test_list, base_rates = [], [], [], []
        for seed in seeds:
            acc, tx, _ = generate_world_v25(seed=seed, n_days=24, shifted_world=False)
            is_bank_a = (tx["src_bank"] == "BANK_A") | (tx["dst_bank"] == "BANK_A")
            if drop_frac > 0.0:
                rng = np.random.default_rng(seed + 9000 + int(drop_frac * 100))
                other_idx = tx.index[~is_bank_a].to_numpy()
                drop_n = int(len(other_idx) * drop_frac)
                drop_ids = set(rng.choice(other_idx, size=drop_n, replace=False).tolist())
                tx_obs = tx.drop(index=drop_ids).reset_index(drop=True)
            else:
                tx_obs = tx

            feat = extract_temporal_edge_features(tx_obs, acc)
            tr = feat[feat["day"] <= 15]
            te_fixed = feat[(feat["day"] >= 19) & ((feat["src_bank"] == "BANK_A") | (feat["dst_bank"] == "BANK_A"))]

            clf = HistGradientBoostingClassifier(
                max_iter=150, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed
            )
            clf.fit(tr[ALL_FEATURES].to_numpy(np.float64), tr["is_fraud_edge"].to_numpy())
            p = clf.predict_proba(te_fixed[ALL_FEATURES].to_numpy(np.float64))[:, 1]
            yt = te_fixed["is_fraud_edge"].to_numpy()

            pr_list.append(float(average_precision_score(yt, p)))
            roc_list.append(float(roc_auc_score(yt, p)))
            n_test_list.append(len(te_fixed))
            base_rates.append(100.0 * float(yt.mean()))

        summary[f"hide_{int(drop_frac * 100)}pct_other_banks"] = {
            "n_test_bank_a_exact": n_test_list,
            "base_rate_pct_exact": [round(b, 4) for b in base_rates],
            "pr_auc": bootstrap_ci95(pr_list, bounds=(0.0, 1.0)),
            "roc_auc": bootstrap_ci95(roc_list, bounds=(0.0, 1.0)),
        }

    (out_dir / "xbank_fixed_eval.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    md = [
        "# Fixed-Test-Set Cross-Bank Visibility Check (`v3.3.0`, Seeds `42–44`)",
        "",
        "> **Controlled design:** `BANK_A`-visible test rows (`src_bank == BANK_A` or `dst_bank == BANK_A`) "
        "and test base rates are **100% identical** across all three conditions. Only non-`BANK_A` ecosystem "
        "edges are hidden (`0% / 30% / 50%`).",
        "",
        "| Hidden Other-Bank History | `n_test` (Exact per Seed) | Test Base Rate % | PR-AUC [95% CI] | ROC-AUC [95% CI] |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ]
    for k, v in summary.items():
        md.append(
            f"| `{k}` | `{v['n_test_bank_a_exact']}` | `{v['base_rate_pct_exact']}` | "
            f"{v['pr_auc']['mean']:.3f} ± {v['pr_auc']['std']:.3f} [{v['pr_auc']['ci95_lo']:.3f}, {v['pr_auc']['ci95_hi']:.3f}] | "
            f"{v['roc_auc']['mean']:.3f} ± {v['roc_auc']['std']:.3f} [{v['roc_auc']['ci95_lo']:.3f}, {v['roc_auc']['ci95_hi']:.3f}] |"
        )
    (out_dir / "xbank_fixed_eval.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
