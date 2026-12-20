"""
Revision v2 Rigorous Evaluation Suite (Addressing Board Review Points 2.1-3.1)
================================================================================
Fixes every methodological deficiency identified in the peer-review report:
  1. Terminological precision: strictly "leakage-controlled / rolling temporal"
     (NO overstated "causal" claims).
  2. Multi-seed robustness: 5 independent seeds reporting mean, std, and 95% CI.
  3. Truly independent OOD world: NEW seed, NEW account population, DIFFERENT
     merchant traffic / arrival rates / bank distribution + stealthier fraud.
  4. Leave-One-Fraud-Type-Out (LOTO) CV across all 5 typologies.
  5. Apples-to-apples fixed-FPR operational comparison (0.1%, 0.5%, 1.0% FPR) +
     PR-AUC (threshold-free) + classic rule-based banking heuristic baseline.
  6. Honest Innocent-Sink Guard audit: standalone Precision/Recall/F1/PR-AUC/
     ROC-AUC/Brier score, low-history innocent stress subset, and threshold
     sensitivity sweep across [0.20, 0.35, 0.50, 0.65, 0.80].
  7. Principled timestamp-based Blanket-Freeze retention curve across complaint
     delays D in {15m, 30m, 60m, 180m} — removes the arbitrary min(L1, sink) rule.
  8. Case-level detection recall and interception-delay metrics alongside edge metrics.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import ALL_FEATURES, FLAT_FEATURES, GRAPH_FEATURES, TEMPORAL_FEATURES, extract_temporal_edge_features
from .generate_data import (
    BANKS,
    BASE_EPOCH,
    DAY_SEC,
    SimConfig,
    _generate_background_traffic,
    _inject_fraud_cases,
    build_accounts,
)


def bootstrap_ci95(
    vals: List[float],
    bounds: Tuple[float | None, float | None] = (None, None),
    n_boot: int = 2000,
    seed: int = 42,
) -> dict:
    """
    Deterministic percentile bootstrap 95% CI, naturally respecting metric bounds
    (e.g., [0, 1] for AUC/PR-AUC/Recall, [0, 100] for percentages, [0, None) for delays).
    """
    a = np.asarray(vals, dtype=np.float64)
    n = len(a)
    m = float(np.mean(a))
    s = float(np.std(a, ddof=1)) if n > 1 else 0.0
    if n <= 1 or np.allclose(a, a[0]):
        lo = hi = float(a[0]) if n >= 1 else 0.0
    else:
        rng = np.random.default_rng(seed)
        samples = rng.choice(a, size=(n_boot, n), replace=True).mean(axis=1)
        lo = float(np.percentile(samples, 2.5))
        hi = float(np.percentile(samples, 97.5))
    b_lo, b_hi = bounds
    if b_lo is not None:
        lo = max(b_lo, lo)
        hi = max(b_lo, hi)
    if b_hi is not None:
        lo = min(b_hi, lo)
        hi = min(b_hi, hi)
    return {"mean": round(m, 4), "std": round(s, 4), "ci95_lo": round(lo, 4), "ci95_hi": round(hi, 4)}


def mean_std_ci95(vals: List[float], bounds: Tuple[float | None, float | None] = (0.0, 1.0)) -> dict:
    return bootstrap_ci95(vals, bounds=bounds)


def threshold_at_target_fpr(y_val: np.ndarray, probs_val: np.ndarray, target_fpr: float) -> float:
    neg = probs_val[y_val == 0]
    if len(neg) == 0:
        return 0.5
    q = max(0.0, min(1.0, 1.0 - target_fpr))
    return float(np.quantile(neg, q))


def _metrics_at_thr(y: np.ndarray, probs: np.ndarray, thr: float) -> dict:
    pred = (probs >= thr).astype(int)
    n_neg = max(1, int((y == 0).sum()))
    return {
        "roc_auc": float(roc_auc_score(y, probs)),
        "pr_auc": float(average_precision_score(y, probs)),
        "f1": float(f1_score(y, pred, zero_division=0)),
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "fpr": float(((pred == 1) & (y == 0)).sum() / n_neg),
        "threshold": float(thr),
    }


def _rule_baseline_score(df: pd.DataFrame) -> np.ndarray:
    """
    Transparent legacy banking rule heuristic (no ML):
    Scores higher for high-value OR rapid pass-through OR unseen fan-out transfers.
    Normalized into [0, 1] for fair PR-AUC / fixed-FPR evaluation.
    """
    amt_s = np.clip((df["log_amount"].to_numpy() - 8.5) / 3.5, 0.0, 1.0)
    hold_s = np.clip((9.0 - df["src_holding_time_log"].to_numpy()) / 4.5, 0.0, 1.0)
    pass_s = np.clip(df["src_in_out_ratio_1h"].to_numpy() / 1.5, 0.0, 1.0)
    fan_s = np.clip(df["src_unique_out_1h"].to_numpy() / 4.0, 0.0, 1.0)
    new_s = 1.0 - df["edge_seen_before"].to_numpy()
    return 0.25 * amt_s + 0.25 * hold_s + 0.20 * pass_s + 0.20 * fan_s + 0.10 * new_s


def generate_world(seed: int, n_days: int = 24, shifted_world: bool = False) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, dict]]:
    """
    Build a complete standalone banking ecosystem.
    When shifted_world=True, changes account population size, bank weights,
    merchant traffic profile, AND fraud timing/smurfing/account mixing so OOD
    does NOT reuse any background row or account ID from the training world.
    """
    rng = np.random.default_rng(seed)
    if shifted_world:
        cfg = SimConfig(
            seed=seed,
            n_days=n_days,
            n_normal_users=620,
            n_students=240,
            n_merchants=110,      # Fewer merchants, different mix
            n_freelancers=130,    # More freelancers (harder negatives!)
            n_dormant_pool=150,
            n_clean_organizers=50,
            n_cashout_sinks=65,
        )
    else:
        cfg = SimConfig(
            seed=seed,
            n_days=n_days,
            n_normal_users=560,
            n_students=180,
            n_merchants=100,
            n_freelancers=80,
            n_dormant_pool=130,
            n_clean_organizers=35,
            n_cashout_sinks=55,
        )

    accounts = build_accounts(cfg, rng)
    if shifted_world:
        # Skew bank distribution differently from training world
        weights = np.array([0.30, 0.22, 0.18, 0.12, 0.10, 0.08])
        accounts["bank_id"] = rng.choice(BANKS, size=len(accounts), p=weights)
        # Prefix IDs distinctly to prove zero entity overlap
        accounts["account_id"] = "IND_" + accounts["account_id"]

    bg_txs, _ = _generate_background_traffic(accounts, cfg, rng)
    n_cases = 110 if not shifted_world else 50
    day_lo = 2 if not shifted_world else 4
    fraud_txs, meta = _inject_fraud_cases(
        accounts, cfg, rng,
        n_cases=n_cases,
        day_range=(day_lo, n_days),
        adaptive_stealth=shifted_world,
        start_tx_idx=700000 + seed * 1000,
        case_prefix="OODW" if shifted_world else f"S{seed}",
    )
    df_tx = pd.DataFrame(bg_txs + fraud_txs).sort_values("timestamp").reset_index(drop=True)
    return accounts, df_tx, meta


def _timestamp_retention_blanket(df_test: pd.DataFrame, case_meta: Dict[str, dict], delay_sec: int) -> dict:
    """
    Principled post-complaint blanket 2-hop retention (NO arbitrary min() formula):
    Given complaint arrival delay D after the victim's first payment t_0, a cash-out
    exit clears if t_exit <= t_0 + D and is frozen/saved ONLY if t_exit > t_0 + D.
    """
    test_cases = [c for c in df_test["case_id"].unique() if c != "BENIGN" and c in case_meta]
    total_exit = 0.0
    saved = 0.0
    all_sinks = set()
    for cid in test_cases:
        sub = df_test[df_test["case_id"] == cid]
        h1 = sub[sub["hop_num"] == 1]
        t0 = int(h1["timestamp"].min()) if len(h1) else int(sub["timestamp"].min())
        exits = sub[sub["is_cashout"] == 1]
        total_exit += float(exits["amount"].sum())
        saved += float(exits[exits["timestamp"] > t0 + delay_sec]["amount"].sum())
        all_sinks.update(case_meta[cid].get("innocent_sinks", []))
    return {
        "delay_min": delay_sec // 60,
        "value_saved_pct": round(100.0 * saved / max(1.0, total_exit), 2),
        "innocent_sinks_frozen_pct": 100.0 if all_sinks else 0.0,
    }


def _strictly_temporal_saved(sub: pd.DataFrame, held_at_ts: Dict[str, int]) -> float:
    exits = sub[sub["is_cashout"] == 1]
    rx_ts = {}
    for r in sub[sub["hop_num"] == 2].itertuples(index=False):
        rx_ts[r.dst] = (r.src, int(r.timestamp))
    saved = 0.0
    for ex in exits.itertuples(index=False):
        if ex.src in held_at_ts and held_at_ts[ex.src] <= int(ex.timestamp):
            saved += float(ex.amount)
        elif ex.src in rx_ts:
            l1_src, t_rx = rx_ts[ex.src]
            if l1_src in held_at_ts and held_at_ts[l1_src] <= t_rx:
                saved += float(ex.amount)
    return saved


def _case_and_policy_metrics(
    df_test: pd.DataFrame,
    case_meta: Dict[str, dict],
    probs: np.ndarray,
    thr: float,
    sink_probs: np.ndarray,
    sink_thr: float,
) -> dict:
    flag = (probs >= thr).astype(int)
    test_cases = sorted([c for c in df_test["case_id"].unique() if c != "BENIGN" and c in case_meta])
    total_exit = 0.0
    saved_bin, saved_smart = 0.0, 0.0
    cases_caught_edge, cases_caught_before_exit = 0, 0
    all_sinks, all_mules = set(), set()
    bin_frozen_sinks, smart_frozen_sinks = set(), set()
    smart_held_mules, bin_held_mules = set(), set()
    delays_s = []

    df_work = df_test.copy()
    df_work["pred_flag"] = flag
    df_work["sink_prob"] = sink_probs

    for cid in test_cases:
        sub = df_work[df_work["case_id"] == cid].sort_values("timestamp")
        h1 = sub[sub["hop_num"] == 1]
        t0 = int(h1["timestamp"].min()) if len(h1) else int(sub["timestamp"].min())
        exits = sub[sub["is_cashout"] == 1]
        total_exit += float(exits["amount"].sum())
        all_sinks.update(case_meta[cid].get("innocent_sinks", []))
        all_mules.update(case_meta[cid].get("relay_mules", []))

        held_bin, held_smart = {}, {}
        caught_any = False
        first_det = None
        for row in sub.itertuples(index=False):
            if row.pred_flag == 1:
                caught_any = True
                if first_det is None:
                    first_det = int(row.timestamp)
                if row.role_dst == 2:
                    held_bin.setdefault(row.dst, int(row.timestamp))
                    bin_held_mules.add(row.dst)
                elif row.role_dst == 1:
                    bin_frozen_sinks.add(row.dst)

                if row.sink_prob < sink_thr:
                    if row.role_dst == 2:
                        held_smart.setdefault(row.dst, int(row.timestamp))
                        smart_held_mules.add(row.dst)
                    elif row.role_dst == 1:
                        smart_frozen_sinks.add(row.dst)

        if caught_any:
            cases_caught_edge += 1
            delays_s.append(first_det - t0)
        sv_b = _strictly_temporal_saved(sub, held_bin)
        sv_s = _strictly_temporal_saved(sub, held_smart)
        saved_bin += sv_b
        saved_smart += sv_s
        if sv_s > 0:
            cases_caught_before_exit += 1

    benign_accts = set(df_work[df_work["is_fraud_edge"] == 0]["dst"].unique()) - all_mules
    benign_bin = set(df_work[(df_work["pred_flag"] == 1) & (df_work["is_fraud_edge"] == 0)]["dst"])
    benign_smart = set(
        df_work[(df_work["pred_flag"] == 1) & (df_work["is_fraud_edge"] == 0) & (df_work["sink_prob"] < sink_thr)]["dst"]
    )
    n_sinks = max(1, len(all_sinks))

    return {
        "n_cases": len(test_cases),
        "n_sinks": len(all_sinks),
        "case_detection_pct": 100.0 * cases_caught_edge / max(1, len(test_cases)),
        "case_interception_pct": 100.0 * cases_caught_before_exit / max(1, len(test_cases)),
        "median_detect_delay_s": float(np.median(delays_s)) if delays_s else -1.0,
        "binary_value_saved_pct": 100.0 * saved_bin / max(1.0, total_exit),
        "smart_value_saved_pct": 100.0 * saved_smart / max(1.0, total_exit),
        "binary_sinks_frozen_pct": 100.0 * len(bin_frozen_sinks) / n_sinks,
        "smart_sinks_frozen_pct": 100.0 * len(smart_frozen_sinks) / n_sinks,
        "binary_benign_fpr_pct": 100.0 * len(benign_bin) / max(1, len(benign_accts)),
        "smart_benign_fpr_pct": 100.0 * len(benign_smart) / max(1, len(benign_accts)),
        "smart_mule_recall_pct": 100.0 * len(smart_held_mules & all_mules) / max(1, len(all_mules)),
    }


def _sink_guard_audit(df_eval: pd.DataFrame, sink_probs: np.ndarray, sink_thr: float = 0.50) -> dict:
    """
    Standalone Innocent-Sink Guard audit reported across three slices:
      1. Overall test dataset (all transfers)
      2. Fraud-adjacent transfer slice (role 1 innocent sink vs role 2 relay mule)
      3. Low-history fraud-adjacent slice (<= 5 prior inflows, hardest edge case)
    """
    y_true = (df_eval["role_dst"] != 2).astype(int).to_numpy()
    y_pred = (sink_probs >= sink_thr).astype(int)

    # Low-history slice: dst_total_in_hist_log <= log1p(5)
    low_mask = df_eval["dst_total_in_hist_log"].to_numpy() <= np.log1p(5)
    # Fraud-adjacent slice: transfers actually inside fraud cases (role 1 innocent sink vs role 2 relay mule)
    adj_mask = df_eval["is_fraud_edge"].to_numpy() == 1

    def slice_stats(mask: np.ndarray) -> dict:
        yt, yp, pr = y_true[mask], y_pred[mask], sink_probs[mask]
        if len(np.unique(yt)) < 2:
            return {"n": int(mask.sum()), "note": "single class"}
        return {
            "n": int(mask.sum()),
            "pos_innocent_n": int((yt == 1).sum()),
            "neg_mule_n": int((yt == 0).sum()),
            "roc_auc": round(float(roc_auc_score(yt, pr)), 4),
            "pr_auc": round(float(average_precision_score(yt, pr)), 4),
            "brier": round(float(brier_score_loss(yt, pr)), 4),
            "innocent_recall": round(float(recall_score(yt, yp, zero_division=0)), 4),
            "innocent_precision": round(float(precision_score(yt, yp, zero_division=0)), 4),
            "mule_leak_rate": round(float(((yp == 1) & (yt == 0)).sum() / max(1, (yt == 0).sum())), 4),
        }

    return {
        "overall": slice_stats(np.ones(len(df_eval), dtype=bool)),
        "fraud_adjacent_only": slice_stats(adj_mask),
        "low_history_le5_inflows": slice_stats(low_mask & adj_mask),
    }


def run_revision_v2(seeds: Tuple[int, ...] = (42, 43, 44, 45, 46)) -> dict:
    SINK_FEATURES = [
        "dst_unique_in_24h",
        "dst_repeat_payer_ratio_hist",
        "dst_total_in_hist_log",
        "dst_unique_out_24h",
        "dst_in_out_ratio_24h",
        "dst_holding_time_prev_log",
        "dst_dormancy_gap_days",
        "dst_age_days",
    ]

    # Aggregators across seeds
    agg_std = {k: {"pr_auc": [], "roc_auc": [], "rec_fpr01": [], "rec_fpr05": [], "rec_fpr10": []}
               for k in ("RuleHeuristic", "LogReg_Flat", "RF_Flat", "HGB_Flat", "HGB_Full", "RF_Full")}
    agg_ood = {k: {"pr_auc": [], "roc_auc": [], "rec_fpr01": [], "rec_fpr05": [], "rec_fpr10": []}
               for k in ("RuleHeuristic", "HGB_Flat", "HGB_Full", "RF_Full")}
    policy_runs_std: List[dict] = []
    policy_runs_ood: List[dict] = []
    blanket_runs_std: Dict[int, List[float]] = {15: [], 30: [], 60: [], 180: []}
    sink_audit_std_runs: List[dict] = []
    sink_audit_ood_runs: List[dict] = []
    sink_sweep_runs: Dict[float, List[Tuple[float, float, float]]] = {t: [] for t in (0.20, 0.35, 0.50, 0.65, 0.80)}

    typos = ["digital_arrest", "task_scam", "mule_smurfing", "wrong_transfer_trap", "qr_diversion"]
    loto_runs: Dict[str, Dict[str, List[float]]] = {
        t: {"roc_auc": [], "pr_auc": [], "recall_at_05": [], "recall_at_08": [], "n_fraud_edges": []}
        for t in typos
    }

    for s_idx, seed in enumerate(seeds):
        print(f"  [Seed {s_idx+1}/{len(seeds)}] seed={seed} — generating train/test + disjoint shifted synthetic OOD world...")
        acc, tx, meta = generate_world(seed=seed, n_days=24, shifted_world=False)
        feat = extract_temporal_edge_features(tx, acc)

        # Disjoint shifted synthetic OOD world: new seed, new account IDs, skewed banks, stealth fraud
        acc_ood, tx_ood, meta_ood = generate_world(seed=seed + 1000, n_days=14, shifted_world=True)
        feat_ood = extract_temporal_edge_features(tx_ood, acc_ood)
        ood_eval = feat_ood[feat_ood["day"] >= 5].reset_index(drop=True)

        tr = feat[feat["day"] <= 15].reset_index(drop=True)
        va = feat[(feat["day"] >= 16) & (feat["day"] <= 18)].reset_index(drop=True)
        te = feat[feat["day"] >= 19].reset_index(drop=True)

        y_tr, y_va, y_te, y_od = (
            tr["is_fraud_edge"].to_numpy(),
            va["is_fraud_edge"].to_numpy(),
            te["is_fraud_edge"].to_numpy(),
            ood_eval["is_fraud_edge"].to_numpy(),
        )

        # Fit models cleanly
        specs = {
            "LogReg_Flat": (Pipeline([("sc", StandardScaler()), ("c", LogisticRegression(max_iter=800, class_weight="balanced", random_state=seed))]), FLAT_FEATURES),
            "RF_Flat": (RandomForestClassifier(n_estimators=160, max_depth=14, min_samples_leaf=2, class_weight="balanced_subsample", n_jobs=-1, random_state=seed), FLAT_FEATURES),
            "HGB_Flat": (HistGradientBoostingClassifier(max_iter=180, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed), FLAT_FEATURES),
            "HGB_Full": (HistGradientBoostingClassifier(max_iter=180, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed), ALL_FEATURES),
            "RF_Full": (RandomForestClassifier(n_estimators=160, max_depth=14, min_samples_leaf=2, class_weight="balanced_subsample", n_jobs=-1, random_state=seed), ALL_FEATURES),
        }

        probs_te, probs_va, probs_od = {}, {}, {}
        for name, (mdl, cols) in specs.items():
            mdl.fit(tr[cols].to_numpy(np.float64), y_tr)
            probs_va[name] = mdl.predict_proba(va[cols].to_numpy(np.float64))[:, 1]
            probs_te[name] = mdl.predict_proba(te[cols].to_numpy(np.float64))[:, 1]
            probs_od[name] = mdl.predict_proba(ood_eval[cols].to_numpy(np.float64))[:, 1]

        # Classic rule-based banking heuristic baseline
        probs_va["RuleHeuristic"] = _rule_baseline_score(va)
        probs_te["RuleHeuristic"] = _rule_baseline_score(te)
        probs_od["RuleHeuristic"] = _rule_baseline_score(ood_eval)

        for name in agg_std:
            agg_std[name]["pr_auc"].append(float(average_precision_score(y_te, probs_te[name])))
            agg_std[name]["roc_auc"].append(float(roc_auc_score(y_te, probs_te[name])))
            for fpr_tag, fpr_val in (("rec_fpr01", 0.001), ("rec_fpr05", 0.005), ("rec_fpr10", 0.01)):
                t_fpr = threshold_at_target_fpr(y_va, probs_va[name], fpr_val)
                agg_std[name][fpr_tag].append(_metrics_at_thr(y_te, probs_te[name], t_fpr)["recall"])

        for name in agg_ood:
            agg_ood[name]["pr_auc"].append(float(average_precision_score(y_od, probs_od[name])))
            agg_ood[name]["roc_auc"].append(float(roc_auc_score(y_od, probs_od[name])))
            for fpr_tag, fpr_val in (("rec_fpr01", 0.001), ("rec_fpr05", 0.005), ("rec_fpr10", 0.01)):
                t_fpr = threshold_at_target_fpr(y_va, probs_va[name], fpr_val)
                agg_ood[name][fpr_tag].append(_metrics_at_thr(y_od, probs_od[name], t_fpr)["recall"])

        # Innocent-Sink Guard trained ONLY on train split, audited independently on test & OOD world
        sink_mdl = HistGradientBoostingClassifier(max_iter=150, max_depth=6, learning_rate=0.06, class_weight="balanced", random_state=seed)
        y_sink_tr = (tr["role_dst"] != 2).astype(int).to_numpy()
        sink_mdl.fit(tr[SINK_FEATURES].to_numpy(np.float64), y_sink_tr)
        sp_te = sink_mdl.predict_proba(te[SINK_FEATURES].to_numpy(np.float64))[:, 1]
        sp_od = sink_mdl.predict_proba(ood_eval[SINK_FEATURES].to_numpy(np.float64))[:, 1]

        sink_audit_std_runs.append(_sink_guard_audit(te, sp_te, 0.50))
        sink_audit_ood_runs.append(_sink_guard_audit(ood_eval, sp_od, 0.50))

        # Fixed operational threshold at 0.1% validation FPR (apples-to-apples!)
        op_thr = threshold_at_target_fpr(y_va, probs_va["HGB_Full"], 0.001)
        policy_runs_std.append(_case_and_policy_metrics(te, meta, probs_te["HGB_Full"], op_thr, sp_te, 0.50))
        policy_runs_ood.append(_case_and_policy_metrics(ood_eval, meta_ood, probs_od["HGB_Full"], op_thr, sp_od, 0.50))

        for sthr in sink_sweep_runs:
            pm = _case_and_policy_metrics(te, meta, probs_te["HGB_Full"], op_thr, sp_te, sthr)
            sink_sweep_runs[sthr].append((pm["smart_value_saved_pct"], pm["smart_sinks_frozen_pct"], pm["smart_benign_fpr_pct"]))

        # Principled timestamp-based blanket-freeze retention across delays (NO min() hack!)
        for d_min in (15, 30, 60, 180):
            blanket_runs_std[d_min].append(_timestamp_retention_blanket(te, meta, d_min * 60)["value_saved_pct"])

        # Run Leave-One-Fraud-Type-Out (LOTO) CV on EVERY seed for multi-seed CIs
        print(f"    [LOTO seed={seed}] Evaluating 5 held-out unseen typologies...")
        for held_out in typos:
            tr_loto = feat[(feat["day"] <= 18) & (feat["scenario"] != held_out)].reset_index(drop=True)
            te_loto = feat[(feat["day"] >= 19) & ((feat["is_fraud_edge"] == 0) | (feat["scenario"] == held_out))].reset_index(drop=True)
            m_loto = HistGradientBoostingClassifier(max_iter=180, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed)
            m_loto.fit(tr_loto[ALL_FEATURES].to_numpy(np.float64), tr_loto["is_fraud_edge"].to_numpy())
            p_loto = m_loto.predict_proba(te_loto[ALL_FEATURES].to_numpy(np.float64))[:, 1]
            yt_loto = te_loto["is_fraud_edge"].to_numpy()
            loto_runs[held_out]["n_fraud_edges"].append(float(yt_loto.sum()))
            loto_runs[held_out]["roc_auc"].append(float(roc_auc_score(yt_loto, p_loto)))
            loto_runs[held_out]["pr_auc"].append(float(average_precision_score(yt_loto, p_loto)))
            loto_runs[held_out]["recall_at_05"].append(float(recall_score(yt_loto, (p_loto >= 0.5).astype(int), zero_division=0)))
            loto_runs[held_out]["recall_at_08"].append(float(recall_score(yt_loto, (p_loto >= 0.8).astype(int), zero_division=0)))

    # Summarize multi-seed distributions
    def pack_agg(d):
        return {k: {m: mean_std_ci95(v) for m, v in metrics.items()} for k, metrics in d.items()}

    def pack_loto(lr):
        out = {}
        for t, metrics in lr.items():
            out[t] = {
                "n_fraud_edges_mean": round(float(np.mean(metrics["n_fraud_edges"])), 1),
                "roc_auc": mean_std_ci95(metrics["roc_auc"]),
                "pr_auc": mean_std_ci95(metrics["pr_auc"]),
                "recall_at_05": mean_std_ci95(metrics["recall_at_05"]),
                "recall_at_08": mean_std_ci95(metrics["recall_at_08"]),
            }
        return out

    def pack_paired_delta(a_vals: List[float], b_vals: List[float]) -> dict:
        diffs = [float(a - b) for a, b in zip(a_vals, b_vals)]
        return bootstrap_ci95(diffs, bounds=(-1.0, 1.0))

    def pack_sink_multiseed(runs: List[dict]) -> dict:
        out = {}
        for sl in ("overall", "fraud_adjacent_only", "low_history_le5_inflows"):
            valid = [r[sl] for r in runs if "pr_auc" in r[sl]]
            if not valid:
                out[sl] = {"n_seeds_valid": 0, "note": "insufficient dual-class seeds"}
                continue
            out[sl] = {"n_seeds_valid": len(valid)}
            for metric in ("roc_auc", "pr_auc", "brier", "innocent_recall", "innocent_precision", "mule_leak_rate"):
                out[sl][metric] = mean_std_ci95([v[metric] for v in valid])
        return out

    def pack_policy(runs):
        keys = [k for k in runs[0].keys() if isinstance(runs[0][k], (int, float))]
        out = {}
        for k in keys:
            if k.endswith("_pct"):
                out[k] = bootstrap_ci95([r[k] for r in runs], bounds=(0.0, 100.0))
            else:
                out[k] = bootstrap_ci95([r[k] for r in runs], bounds=(0.0, None))
        return out

    sink_sweep_summary = {}
    for sthr, triples in sink_sweep_runs.items():
        sink_sweep_summary[str(sthr)] = {
            "value_saved_pct": bootstrap_ci95([x[0] for x in triples], bounds=(0.0, 100.0)),
            "sinks_frozen_pct": bootstrap_ci95([x[1] for x in triples], bounds=(0.0, 100.0)),
            "benign_fpr_pct": bootstrap_ci95([x[2] for x in triples], bounds=(0.0, 100.0)),
        }

    paired_deltas_std = {
        "HGB_Full_minus_HGB_Flat_pr_auc": pack_paired_delta(agg_std["HGB_Full"]["pr_auc"], agg_std["HGB_Flat"]["pr_auc"]),
        "HGB_Full_minus_HGB_Flat_rec_fpr01": pack_paired_delta(agg_std["HGB_Full"]["rec_fpr01"], agg_std["HGB_Flat"]["rec_fpr01"]),
        "HGB_Full_minus_RuleHeuristic_pr_auc": pack_paired_delta(agg_std["HGB_Full"]["pr_auc"], agg_std["RuleHeuristic"]["pr_auc"]),
        "RF_Full_minus_HGB_Flat_pr_auc": pack_paired_delta(agg_std["RF_Full"]["pr_auc"], agg_std["HGB_Flat"]["pr_auc"]),
    }
    paired_deltas_ood = {
        "HGB_Full_minus_HGB_Flat_pr_auc": pack_paired_delta(agg_ood["HGB_Full"]["pr_auc"], agg_ood["HGB_Flat"]["pr_auc"]),
        "RF_Full_minus_HGB_Flat_pr_auc": pack_paired_delta(agg_ood["RF_Full"]["pr_auc"], agg_ood["HGB_Flat"]["pr_auc"]),
        "HGB_Full_minus_RuleHeuristic_pr_auc": pack_paired_delta(agg_ood["HGB_Full"]["pr_auc"], agg_ood["RuleHeuristic"]["pr_auc"]),
        "RF_Full_minus_HGB_Full_rec_fpr05": pack_paired_delta(agg_ood["RF_Full"]["rec_fpr05"], agg_ood["HGB_Full"]["rec_fpr05"]),
    }

    return {
        "n_seeds": len(seeds),
        "seeds": list(seeds),
        "ci_method": "Percentile bootstrap 95% CI (2,000 resamples, seed=42, bounded)",
        "ood_scope": "Disjoint synthetic shifted-OOD world (same simulator family; NOT external third-party data)",
        "operating_point": "Validation FPR = 0.1% (apples-to-apples across models; plus 0.5% and 1.0%)",
        "std_multiseed": pack_agg(agg_std),
        "independent_ood_multiseed": pack_agg(agg_ood),
        "paired_deltas_std": paired_deltas_std,
        "paired_deltas_ood": paired_deltas_ood,
        "loto_unseen_typology_multiseed": pack_loto(loto_runs),
        "policy_std_at_fpr01": pack_policy(policy_runs_std),
        "policy_ood_at_fpr01": pack_policy(policy_runs_ood),
        "blanket_retention_by_delay_min_std": {
            str(k): bootstrap_ci95(v, bounds=(0.0, 100.0)) for k, v in blanket_runs_std.items()
        },
        "sink_guard_audit_std_multiseed": pack_sink_multiseed(sink_audit_std_runs),
        "sink_guard_audit_ood_multiseed": pack_sink_multiseed(sink_audit_ood_runs),
        "sink_guard_audit_std_seed0": sink_audit_std_runs[0],
        "sink_guard_audit_ood_seed0": sink_audit_ood_runs[0],
        "sink_guard_threshold_sweep_std": sink_sweep_summary,
    }
