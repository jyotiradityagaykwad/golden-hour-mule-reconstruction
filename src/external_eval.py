"""
External Third-Party Public Benchmark Adapter (PaySim & IBM AML)
================================================================
Maps two standard public financial-crime datasets into the exact same
leakage-controlled, strictly temporal feature schema (`src/features.py`)
used in our synthetic benchmark:

  1. PaySim (Lopez-Rojas et al., 2016):
       PS_20174392719_1491204439457_log.csv
  2. IBM AML (Altman et al., NeurIPS 2023):
       HI-Small_Trans.csv / LI-Small_Trans.csv

Usage:
  python -m src.external_eval --dataset paysim --path data/external/PS_20174392719_1491204439457_log.csv
  python -m src.external_eval --dataset ibm_aml --path data/external/HI-Small_Trans.csv
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import average_precision_score, recall_score, roc_auc_score

from .features import ALL_FEATURES, FLAT_FEATURES, extract_temporal_edge_features


def load_paysim(path: Path, max_rows: int | None = 250000) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Convert PaySim CSV into the canonical (accounts, transactions) schema."""
    usecols = ["step", "type", "amount", "nameOrig", "nameDest", "isFraud"]
    df = pd.read_csv(path, usecols=usecols, nrows=max_rows)
    # PaySim step = 1 hour
    ts = (df["step"].astype(np.int64) - 1) * 3600
    day = (ts // 86400) + 1
    channel = np.where(df["type"].isin(["PAYMENT"]), "UPI_MERCHANT", "UPI_P2P")
    tx = pd.DataFrame(
        {
            "tx_id": [f"PS{i:08d}" for i in range(len(df))],
            "timestamp": ts.to_numpy(),
            "day": day.to_numpy(),
            "src": df["nameOrig"].astype(str).to_numpy(),
            "dst": df["nameDest"].astype(str).to_numpy(),
            "src_bank": "PAYSIM_ORIGIN",
            "dst_bank": np.where(df["nameDest"].astype(str).str.startswith("M"), "PAYSIM_MERCHANT", "PAYSIM_BANK"),
            "cross_bank": 1,
            "amount": df["amount"].astype(float).to_numpy(),
            "channel": channel,
            "scenario": np.where(df["isFraud"] == 1, "paysim_fraud", "benign"),
            "case_id": "EXTERNAL",
            "role_src": 0,
            "role_dst": np.where(df["isFraud"] == 1, 2, 0),
            "is_fraud_edge": df["isFraud"].astype(int).to_numpy(),
            "hop_num": 0,
            "is_cashout": df["type"].eq("CASH_OUT").astype(int).to_numpy(),
        }
    )
    all_accs = pd.unique(pd.concat([tx["src"], tx["dst"]], ignore_index=True))
    accounts = pd.DataFrame(
        {
            "account_id": all_accs,
            "bank_id": "PAYSIM",
            "archetype": "external",
            "account_age_days": 180,  # Neutral constant: PaySim does not expose account age
        }
    )
    return accounts, tx


def load_ibm_aml(path: Path, max_rows: int | None = 250000) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Convert IBM AML (NeurIPS 2023) CSV into the canonical (accounts, transactions) schema."""
    df = pd.read_csv(path, nrows=max_rows)
    dt = pd.to_datetime(df["Timestamp"], utc=True, errors="coerce")
    if dt.isna().any():
        bad_n = int(dt.isna().sum())
        raise ValueError(f"IBM AML input contains {bad_n} malformed/unparseable Timestamp row(s).")
    ts = (dt.astype("int64") // 10**9).to_numpy()
    t_min = int(np.min(ts))
    day = ((ts - t_min) // 86400) + 1
    src = df["From Bank"].astype(str) + "_" + df["Account"].astype(str)
    dst = df["To Bank"].astype(str) + "_" + df["Account.1"].astype(str)
    amt_col = "Amount Paid" if "Amount Paid" in df.columns else "Amount Received"
    label = df["Is Laundering"].astype(int).to_numpy()

    tx = pd.DataFrame(
        {
            "tx_id": [f"IBM{i:08d}" for i in range(len(df))],
            "timestamp": ts,
            "day": day,
            "src": src.to_numpy(),
            "dst": dst.to_numpy(),
            "src_bank": df["From Bank"].astype(str).to_numpy(),
            "dst_bank": df["To Bank"].astype(str).to_numpy(),
            "cross_bank": (df["From Bank"].astype(str) != df["To Bank"].astype(str)).astype(int).to_numpy(),
            "amount": df[amt_col].astype(float).to_numpy(),
            "channel": "UPI_P2P",
            "scenario": np.where(label == 1, "ibm_laundering", "benign"),
            "case_id": "EXTERNAL",
            "role_src": 0,
            "role_dst": np.where(label == 1, 2, 0),
            "is_fraud_edge": label,
            "hop_num": 0,
            "is_cashout": 0,
        }
    )
    all_accs = pd.unique(pd.concat([tx["src"], tx["dst"]], ignore_index=True))
    accounts = pd.DataFrame(
        {
            "account_id": all_accs,
            "bank_id": "IBM_AML",
            "archetype": "external",
            "account_age_days": 180,  # Neutral constant: IBM AML does not expose account age
        }
    )
    return accounts, tx


def split_by_timestamp_boundaries(
    feat: pd.DataFrame,
    train_frac: float = 0.60,
    val_frac: float = 0.15,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Split a chronologically sorted feature DataFrame strictly at whole-timestamp
    boundaries so no identical timestamp ever appears in more than one split.
    """
    ts_counts = feat["timestamp"].value_counts().sort_index()
    unique_ts = ts_counts.index.to_numpy()
    if len(unique_ts) < 3:
        raise ValueError(f"Need at least 3 distinct timestamps for 3-way split; found {len(unique_ts)}.")

    cum = np.cumsum(ts_counts.to_numpy())
    n = int(cum[-1])
    target_tr = n * train_frac
    target_va = n * (train_frac + val_frac)

    # Reserve at least 1 timestamp for val and 1 for test
    cut_tr = int(np.argmin(np.abs(cum[:-2] - target_tr)))
    va_slice = cum[cut_tr + 1 : -1]
    cut_va = cut_tr + 1 + int(np.argmin(np.abs(va_slice - target_va)))

    ts_tr_end = unique_ts[cut_tr]
    ts_va_end = unique_ts[cut_va]

    tr = feat[feat["timestamp"] <= ts_tr_end]
    va = feat[(feat["timestamp"] > ts_tr_end) & (feat["timestamp"] <= ts_va_end)]
    te = feat[feat["timestamp"] > ts_va_end]

    if int(tr["timestamp"].max()) >= int(va["timestamp"].min()) or int(va["timestamp"].max()) >= int(te["timestamp"].min()):
        raise AssertionError("Timestamp-boundary split invariant violated.")

    return tr, va, te


def evaluate_external(
    accounts: pd.DataFrame,
    tx: pd.DataFrame,
    seed: int = 42,
) -> Dict[str, dict]:
    """Chronological ~60/15/25 whole-timestamp-boundary split comparing Flat vs Full features."""
    feat = extract_temporal_edge_features(tx, accounts)
    tr, va, te = split_by_timestamp_boundaries(feat, train_frac=0.60, val_frac=0.15)

    y_tr = tr["is_fraud_edge"].to_numpy()
    y_va = va["is_fraud_edge"].to_numpy()
    y_te = te["is_fraud_edge"].to_numpy()

    if len(np.unique(y_tr)) < 2 or len(np.unique(y_te)) < 2:
        raise ValueError("External sample slice must contain both benign and fraud rows.")

    test_prev = float(y_te.mean())
    out: Dict[str, dict] = {
        "split": {
            "method": "chronological_timestamp_boundary",
            "train_n": len(tr), "train_pos": int(y_tr.sum()),
            "train_ts_min": int(tr["timestamp"].min()), "train_ts_max": int(tr["timestamp"].max()),
            "train_unique_ts": int(tr["timestamp"].nunique()),
            "val_n": len(va), "val_pos": int(y_va.sum()),
            "val_ts_min": int(va["timestamp"].min()), "val_ts_max": int(va["timestamp"].max()),
            "val_unique_ts": int(va["timestamp"].nunique()),
            "test_n": len(te), "test_pos": int(y_te.sum()),
            "test_ts_min": int(te["timestamp"].min()), "test_ts_max": int(te["timestamp"].max()),
            "test_unique_ts": int(te["timestamp"].nunique()),
            "test_prevalence": round(test_prev, 6),
        },
        "models": {},
    }

    configs = [
        ("HGB_Flat", HistGradientBoostingClassifier(max_iter=180, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed), FLAT_FEATURES),
        ("HGB_Full", HistGradientBoostingClassifier(max_iter=180, max_depth=7, learning_rate=0.06, class_weight="balanced", random_state=seed), ALL_FEATURES),
        ("RF_Full", RandomForestClassifier(n_estimators=160, max_depth=14, min_samples_leaf=2, class_weight="balanced_subsample", n_jobs=-1, random_state=seed), ALL_FEATURES),
    ]
    for name, mdl, cols in configs:
        mdl.fit(tr[cols].to_numpy(np.float64), y_tr)
        p_va = mdl.predict_proba(va[cols].to_numpy(np.float64))[:, 1]
        p_te = mdl.predict_proba(te[cols].to_numpy(np.float64))[:, 1]
        thr_01 = float(np.quantile(p_va[y_va == 0], 0.999)) if (y_va == 0).any() else 0.5
        thr_05 = float(np.quantile(p_va[y_va == 0], 0.995)) if (y_va == 0).any() else 0.5
        ap = float(average_precision_score(y_te, p_te))
        out["models"][name] = {
            "roc_auc": round(float(roc_auc_score(y_te, p_te)), 4),
            "pr_auc": round(ap, 4),
            "pr_auc_lift_vs_prevalence": round(ap / test_prev, 2) if test_prev > 0 else None,
            "recall_at_01pct_fpr": round(float(recall_score(y_te, (p_te >= thr_01).astype(int), zero_division=0)), 4),
            "recall_at_05pct_fpr": round(float(recall_score(y_te, (p_te >= thr_05).astype(int), zero_division=0)), 4),
        }
    return out


def main():
    parser = argparse.ArgumentParser(description="Evaluate rolling graph-temporal features on PaySim or IBM AML.")
    parser.add_argument("--dataset", choices=["paysim", "ibm_aml"], required=True)
    parser.add_argument("--path", type=Path, required=True)
    parser.add_argument("--max-rows", type=int, default=250000)
    parser.add_argument("--out", type=Path, default=Path("outputs/external_eval.json"))
    args = parser.parse_args()

    if not args.path.exists():
        raise FileNotFoundError(f"Dataset not found: {args.path}")

    accounts, tx = load_paysim(args.path, args.max_rows) if args.dataset == "paysim" else load_ibm_aml(args.path, args.max_rows)
    res = evaluate_external(accounts, tx)
    res["dataset"] = args.dataset
    res["source_path"] = str(args.path)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
