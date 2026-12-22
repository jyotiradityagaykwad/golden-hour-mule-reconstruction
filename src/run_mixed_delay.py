"""
Mixed-Delay Training Experiment (v3.2.0 — Item #4)
==================================================
Directly compares:
  - Fast-only-trained `HGB_Full` (trained strictly on 25s-4m dwell)
  - Mixed-delay-trained `HGB_Full` (trained on balanced mix of fast 25s-4m,
    medium 10-30m, and slow 1-4h dwell cases)
Evaluated on separate test worlds (seeds+500) across all three dwell regimes:
  fast_25s_4m, medium_10m_30m, slow_1h_4h.

Writes outputs/v3_2/mixed_delay_results.{json,md}.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, recall_score, roc_auc_score

os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 4))

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.eval_v2 import bootstrap_ci95, threshold_at_target_fpr
from src.features import ALL_FEATURES, extract_temporal_edge_features
from src.generate_data import (
    BASE_EPOCH,
    DAY_SEC,
    SimConfig,
    _generate_background_traffic,
    _inject_fraud_cases,
    build_accounts,
)
from src.sensitivity_v3 import _custom_delay_world

REGIMES: Dict[str, Tuple[int, int]] = {
    "fast_25s_4m": (25, 240),
    "medium_10m_30m": (600, 1800),
    "slow_1h_4h": (3600, 14400),
}


def _mixed_delay_train_world(seed: int, n_cases: int = 120) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Build a 24-day world whose fraud cases cycle evenly across fast/medium/slow dwell."""
    rng = np.random.default_rng(seed)
    cfg = SimConfig(
        seed=seed, n_days=24, n_normal_users=560, n_students=180,
        n_merchants=100, n_freelancers=80, n_dormant_pool=130,
        n_clean_organizers=35, n_cashout_sinks=55,
    )
    acc = build_accounts(cfg, rng)
    bg_txs, _ = _generate_background_traffic(acc, cfg, rng, cashout_bg_traffic=True)
    fraud_txs, _ = _inject_fraud_cases(
        acc, cfg, rng, n_cases=n_cases, day_range=(2, cfg.n_days),
        adaptive_stealth=False, start_tx_idx=760000 + seed * 1000,
        case_prefix=f"MIX_{seed}", harder_overlap=False,
    )
    regime_list = list(REGIMES.values())
    by_case: Dict[str, List[dict]] = {}
    for row in fraud_txs:
        by_case.setdefault(row["case_id"], []).append(row)
    for idx, cid in enumerate(sorted(by_case.keys())):
        lo, hi = regime_list[idx % len(regime_list)]
        rows = by_case[cid]
        rows.sort(key=lambda r: (r["hop_num"], r["timestamp"]))
        h1_ts = max(r["timestamp"] for r in rows if r["hop_num"] == 1)
        cur = h1_ts
        for r in rows:
            if r["hop_num"] >= 2:
                cur += int(rng.integers(lo, hi + 1))
                r["timestamp"] = cur
                r["day"] = int((cur - BASE_EPOCH) // DAY_SEC) + 1
    df_tx = pd.DataFrame(bg_txs + fraud_txs).sort_values("timestamp").reset_index(drop=True)
    return acc, df_tx


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    seeds = (42, 43, 44)
    out_dir = ROOT / "outputs" / "v3_2"
    out_dir.mkdir(parents=True, exist_ok=True)

    results: Dict[str, Dict[str, Dict[str, List[float]]]] = {
        "fast_only_trained": {k: {"pr_auc": [], "roc_auc": [], "rec_fpr01": []} for k in REGIMES},
        "mixed_delay_trained": {k: {"pr_auc": [], "roc_auc": [], "rec_fpr01": []} for k in REGIMES},
    }

    for seed in seeds:
        print(f"  [Mixed-Delay] seed={seed}...")
        # Fast-only model
        acc_f, tx_f = _custom_delay_world(seed=seed, delay_range_sec=(25, 240), n_cases=110)
        ff = extract_temporal_edge_features(tx_f, acc_f)
        tr_f, va_f = ff[ff["day"] <= 15], ff[(ff["day"] >= 16) & (ff["day"] <= 18)]
        clf_fast = HistGradientBoostingClassifier(max_iter=150, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed)
        clf_fast.fit(tr_f[ALL_FEATURES].to_numpy(np.float64), tr_f["is_fraud_edge"].to_numpy())
        thr_fast = threshold_at_target_fpr(
            va_f["is_fraud_edge"].to_numpy(),
            clf_fast.predict_proba(va_f[ALL_FEATURES].to_numpy(np.float64))[:, 1],
            0.001,
        )

        # Mixed-delay model (equal thirds fast/medium/slow)
        acc_m, tx_m = _mixed_delay_train_world(seed=seed, n_cases=120)
        fm = extract_temporal_edge_features(tx_m, acc_m)
        tr_m, va_m = fm[fm["day"] <= 15], fm[(fm["day"] >= 16) & (fm["day"] <= 18)]
        clf_mix = HistGradientBoostingClassifier(max_iter=150, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed)
        clf_mix.fit(tr_m[ALL_FEATURES].to_numpy(np.float64), tr_m["is_fraud_edge"].to_numpy())
        thr_mix = threshold_at_target_fpr(
            va_m["is_fraud_edge"].to_numpy(),
            clf_mix.predict_proba(va_m[ALL_FEATURES].to_numpy(np.float64))[:, 1],
            0.001,
        )

        # Evaluate both on identical shifted test worlds
        for rname, drng in REGIMES.items():
            acc_e, tx_e = _custom_delay_world(seed=seed + 500, delay_range_sec=drng, n_cases=110)
            fe = extract_temporal_edge_features(tx_e, acc_e)
            te = fe[fe["day"] >= 19]
            X_te = te[ALL_FEATURES].to_numpy(np.float64)
            y_te = te["is_fraud_edge"].to_numpy()
            for tag, clf, thr in (("fast_only_trained", clf_fast, thr_fast), ("mixed_delay_trained", clf_mix, thr_mix)):
                p = clf.predict_proba(X_te)[:, 1]
                results[tag][rname]["pr_auc"].append(float(average_precision_score(y_te, p)))
                results[tag][rname]["roc_auc"].append(float(roc_auc_score(y_te, p)))
                results[tag][rname]["rec_fpr01"].append(float(recall_score(y_te, (p >= thr).astype(int), zero_division=0)))

    packed = {
        "seeds": list(seeds),
        "comparison": {
            tag: {
                rname: {m: bootstrap_ci95(v, bounds=(0.0, 1.0)) for m, v in ms.items()}
                for rname, ms in rmap.items()
            }
            for tag, rmap in results.items()
        },
    }
    (out_dir / "mixed_delay_results.json").write_text(json.dumps(packed, indent=2), encoding="utf-8")

    md = [
        "# Mixed-Delay Training vs. Fast-Only Training (`v3.2.0`, Seeds `42–44`)",
        "",
        "| Training Regime | Eval Dwell Regime | PR-AUC [95% CI] | ROC-AUC | Recall @ 0.1% FPR |",
        "| :--- | :--- | :---: | :---: | :---: |",
    ]
    for tag in ("fast_only_trained", "mixed_delay_trained"):
        for rname in REGIMES:
            ms = packed["comparison"][tag][rname]
            md.append(
                f"| `{tag}` | `{rname}` | {ms['pr_auc']['mean']:.3f} ± {ms['pr_auc']['std']:.3f} "
                f"[{ms['pr_auc']['ci95_lo']:.3f}, {ms['pr_auc']['ci95_hi']:.3f}] | "
                f"{ms['roc_auc']['mean']:.3f} | {ms['rec_fpr01']['mean']:.3f} |"
            )

    (out_dir / "mixed_delay_results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
