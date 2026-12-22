"""
Targeted v3.1.0 Sensitivity & Additional Baseline Suite (CPU-Only, 3 Seeds)
===========================================================================
Covers remaining actionable items from the AI-assisted code audit without adding heavy deps:
  1. Additional model families on hardened v2.5.0 world:
     - ExtraTreesClassifier (randomized ensemble)
     - MLPClassifier (shallow neural baseline with StandardScaler)
     compared side-by-side against HGB_Full and RF_Full.
  2. Fraud-rate prevalence sensitivity (n_cases in {50, 110, 200} over 24 days).
  3. Hop-delay regime sensitivity (evaluating trained HGB_Full across fast
     25s-4m, medium 10-30m, and slow 1-4h layering dwell worlds).

Writes outputs/v3_1/sensitivity_and_baselines.{json,md}.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import average_precision_score, recall_score, roc_auc_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 4))

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.eval_v2 import bootstrap_ci95, threshold_at_target_fpr
from src.eval_v2_5 import generate_world_v25
from src.features import ALL_FEATURES, extract_temporal_edge_features
from src.generate_data import (
    BASE_EPOCH,
    DAY_SEC,
    SimConfig,
    _generate_background_traffic,
    _inject_fraud_cases,
    build_accounts,
)


def _custom_delay_world(seed: int, delay_range_sec: Tuple[int, int], n_cases: int = 110) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Generate a hardened world with controlled fraud hop-delay range."""
    rng = np.random.default_rng(seed)
    cfg = SimConfig(
        seed=seed, n_days=24, n_normal_users=560, n_students=180,
        n_merchants=100, n_freelancers=80, n_dormant_pool=130,
        n_clean_organizers=35, n_cashout_sinks=55,
    )
    acc = build_accounts(cfg, rng)
    bg_txs, _ = _generate_background_traffic(acc, cfg, rng, cashout_bg_traffic=True)
    # Build standard fraud first, then shift hop>=2 timestamps inside each case deterministically
    fraud_txs, _ = _inject_fraud_cases(
        acc, cfg, rng, n_cases=n_cases, day_range=(2, cfg.n_days),
        adaptive_stealth=False, start_tx_idx=750000 + seed * 1000,
        case_prefix=f"DLY_{seed}", harder_overlap=False,
    )
    lo, hi = delay_range_sec
    by_case: Dict[str, List[dict]] = {}
    for row in fraud_txs:
        by_case.setdefault(row["case_id"], []).append(row)
    for cid, rows in by_case.items():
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
    out_dir = ROOT / "outputs" / "v3_1"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Additional model baselines (ExtraTrees, MLP vs HGB_Full, RF_Full)
    model_scores: Dict[str, Dict[str, List[float]]] = {
        k: {"pr_auc": [], "roc_auc": [], "rec_fpr01": []}
        for k in ("HGB_Full", "RF_Full", "ExtraTrees_Full", "MLP_Full")
    }
    for seed in seeds:
        print(f"  [Baselines] seed={seed}...")
        acc, tx, _ = generate_world_v25(seed=seed, n_days=24, shifted_world=False)
        feat = extract_temporal_edge_features(tx, acc)
        tr = feat[feat["day"] <= 15]
        va = feat[(feat["day"] >= 16) & (feat["day"] <= 18)]
        te = feat[feat["day"] >= 19]
        X_tr, y_tr = tr[ALL_FEATURES].to_numpy(np.float64), tr["is_fraud_edge"].to_numpy()
        X_va, y_va = va[ALL_FEATURES].to_numpy(np.float64), va["is_fraud_edge"].to_numpy()
        X_te, y_te = te[ALL_FEATURES].to_numpy(np.float64), te["is_fraud_edge"].to_numpy()

        specs = {
            "HGB_Full": HistGradientBoostingClassifier(max_iter=150, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed),
            "RF_Full": RandomForestClassifier(n_estimators=120, max_depth=14, min_samples_leaf=2, class_weight="balanced_subsample", n_jobs=-1, random_state=seed),
            "ExtraTrees_Full": ExtraTreesClassifier(n_estimators=140, max_depth=16, min_samples_leaf=2, class_weight="balanced_subsample", n_jobs=-1, random_state=seed),
            "MLP_Full": Pipeline([
                ("sc", StandardScaler()),
                ("mlp", MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=60, early_stopping=True, random_state=seed)),
            ]),
        }
        for name, mdl in specs.items():
            mdl.fit(X_tr, y_tr)
            pva = mdl.predict_proba(X_va)[:, 1]
            pte = mdl.predict_proba(X_te)[:, 1]
            thr = threshold_at_target_fpr(y_va, pva, 0.001)
            model_scores[name]["pr_auc"].append(float(average_precision_score(y_te, pte)))
            model_scores[name]["roc_auc"].append(float(roc_auc_score(y_te, pte)))
            model_scores[name]["rec_fpr01"].append(float(recall_score(y_te, (pte >= thr).astype(int), zero_division=0)))

    # 2. Fraud-rate prevalence sensitivity (50, 110, 200 cases in 24 days)
    prev_scores: Dict[str, Dict[str, List[float]]] = {}
    for n_cases in (50, 110, 200):
        tag = f"cases_{n_cases}"
        prev_scores[tag] = {"pr_auc": [], "roc_auc": [], "base_rate_pct": []}
        for seed in seeds:
            print(f"  [Prevalence {tag}] seed={seed}...")
            acc, tx = _custom_delay_world(seed=seed, delay_range_sec=(25, 240), n_cases=n_cases)
            feat = extract_temporal_edge_features(tx, acc)
            tr = feat[feat["day"] <= 15]
            te = feat[feat["day"] >= 19]
            clf = HistGradientBoostingClassifier(max_iter=150, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed)
            clf.fit(tr[ALL_FEATURES].to_numpy(np.float64), tr["is_fraud_edge"].to_numpy())
            p = clf.predict_proba(te[ALL_FEATURES].to_numpy(np.float64))[:, 1]
            yt = te["is_fraud_edge"].to_numpy()
            prev_scores[tag]["pr_auc"].append(float(average_precision_score(yt, p)))
            prev_scores[tag]["roc_auc"].append(float(roc_auc_score(yt, p)))
            prev_scores[tag]["base_rate_pct"].append(100.0 * float(yt.mean()))

    # 3. Hop-delay regime sensitivity (trained on fast 25s-4m; tested on fast / medium / slow!)
    delay_regimes = {
        "fast_25s_4m": (25, 240),
        "medium_10m_30m": (600, 1800),
        "slow_1h_4h": (3600, 14400),
    }
    delay_scores: Dict[str, Dict[str, List[float]]] = {k: {"pr_auc": [], "roc_auc": []} for k in delay_regimes}
    for seed in seeds:
        print(f"  [Hop Delay Shift] seed={seed}...")
        acc_tr, tx_tr = _custom_delay_world(seed=seed, delay_range_sec=(25, 240), n_cases=110)
        f_tr = extract_temporal_edge_features(tx_tr, acc_tr)
        tr_sub = f_tr[f_tr["day"] <= 15]
        clf = HistGradientBoostingClassifier(max_iter=150, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed)
        clf.fit(tr_sub[ALL_FEATURES].to_numpy(np.float64), tr_sub["is_fraud_edge"].to_numpy())
        for rname, drng in delay_regimes.items():
            acc_ev, tx_ev = _custom_delay_world(seed=seed + 500, delay_range_sec=drng, n_cases=110)
            f_ev = extract_temporal_edge_features(tx_ev, acc_ev)
            te_sub = f_ev[f_ev["day"] >= 19]
            p = clf.predict_proba(te_sub[ALL_FEATURES].to_numpy(np.float64))[:, 1]
            yt = te_sub["is_fraud_edge"].to_numpy()
            delay_scores[rname]["pr_auc"].append(float(average_precision_score(yt, p)))
            delay_scores[rname]["roc_auc"].append(float(roc_auc_score(yt, p)))

    res = {
        "seeds": list(seeds),
        "additional_baselines_hardened": {
            k: {m: bootstrap_ci95(v, bounds=(0.0, 1.0)) for m, v in ms.items()}
            for k, ms in model_scores.items()
        },
        "prevalence_sensitivity": {
            k: {
                "base_rate_pct": bootstrap_ci95(ms["base_rate_pct"], bounds=(0.0, 100.0)),
                "pr_auc": bootstrap_ci95(ms["pr_auc"], bounds=(0.0, 1.0)),
                "roc_auc": bootstrap_ci95(ms["roc_auc"], bounds=(0.0, 1.0)),
            }
            for k, ms in prev_scores.items()
        },
        "hop_delay_shift_sensitivity": {
            k: {m: bootstrap_ci95(v, bounds=(0.0, 1.0)) for m, v in ms.items()}
            for k, ms in delay_scores.items()
        },
    }
    (out_dir / "sensitivity_and_baselines.json").write_text(json.dumps(res, indent=2), encoding="utf-8")

    md = [
        "# v3.1.0 Additional Baselines & Sensitivity Suite (Seeds `42–44`)",
        "",
        "## 1. Model Family Comparison on Hardened `v2.5.0` World",
        "| Model | PR-AUC [95% CI] | ROC-AUC | Recall @ 0.1% FPR |",
        "| :--- | :---: | :---: | :---: |",
    ]
    for k, ms in res["additional_baselines_hardened"].items():
        md.append(f"| `{k}` | {ms['pr_auc']['mean']:.3f} ± {ms['pr_auc']['std']:.3f} [{ms['pr_auc']['ci95_lo']:.3f}, {ms['pr_auc']['ci95_hi']:.3f}] | {ms['roc_auc']['mean']:.3f} | {ms['rec_fpr01']['mean']:.3f} |")

    md.extend([
        "",
        "## 2. Fraud Prevalence Sensitivity (`HGB_Full`, 24-day World)",
        "| Fraud Cases | Test Base Rate (%) | PR-AUC [95% CI] | ROC-AUC |",
        "| :--- | :---: | :---: | :---: |",
    ])
    for k, ms in res["prevalence_sensitivity"].items():
        md.append(f"| `{k}` | {ms['base_rate_pct']['mean']:.3f}% | {ms['pr_auc']['mean']:.3f} ± {ms['pr_auc']['std']:.3f} [{ms['pr_auc']['ci95_lo']:.3f}, {ms['pr_auc']['ci95_hi']:.3f}] | {ms['roc_auc']['mean']:.3f} |")

    md.extend([
        "",
        "## 3. Hop-Delay Shift Sensitivity (Trained on Fast `25s–4m`, Evaluated on Shifted Dwell)",
        "| Eval Hop-Delay Regime | PR-AUC [95% CI] | ROC-AUC |",
        "| :--- | :---: | :---: |",
    ])
    for k, ms in res["hop_delay_shift_sensitivity"].items():
        md.append(f"| `{k}` | {ms['pr_auc']['mean']:.3f} ± {ms['pr_auc']['std']:.3f} [{ms['pr_auc']['ci95_lo']:.3f}, {ms['pr_auc']['ci95_hi']:.3f}] | {ms['roc_auc']['mean']:.3f} |")

    (out_dir / "sensitivity_and_baselines.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
