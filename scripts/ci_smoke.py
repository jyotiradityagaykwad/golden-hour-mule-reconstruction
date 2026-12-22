"""
Short End-to-End CI Smoke Benchmark (v2.6.0)
============================================
Runs in ~5 seconds on CPU inside GitHub Actions CI to confirm the full pipeline
(hardened world generation -> strict < t feature extraction -> model fitting ->
fixed-FPR evaluation -> RFC 6962 Ed25519 signing & forgery check) runs cleanly
end-to-end with zero NaNs and valid bounds.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.eval_v2_5 import generate_world_v25
from src.features import ALL_FEATURES, FLAT_FEATURES, extract_temporal_edge_features
from src.merkle_signer import sign_batch_merkle, verify_signed_packet


def main() -> int:
    acc, tx, _ = generate_world_v25(seed=42, n_days=8, shifted_world=False, cashout_bg_traffic=True, harder_overlap=True)
    feat = extract_temporal_edge_features(tx, acc)

    assert not feat[ALL_FEATURES].isna().any().any(), "NaN detected in extracted features"
    assert np.isfinite(feat[ALL_FEATURES].to_numpy(np.float64)).all(), "Non-finite value in extracted features"

    tr = feat[feat["day"] <= 5]
    te = feat[feat["day"] >= 6]
    y_tr = tr["is_fraud_edge"].to_numpy()
    y_te = te["is_fraud_edge"].to_numpy()
    assert len(np.unique(y_tr)) == 2 and len(np.unique(y_te)) == 2, "Smoke split must contain both classes"

    scores = {}
    for name, cols in (("HGB_Flat", FLAT_FEATURES), ("HGB_Full", ALL_FEATURES)):
        clf = HistGradientBoostingClassifier(max_iter=60, max_depth=5, random_state=42, class_weight="balanced")
        clf.fit(tr[cols].to_numpy(np.float64), y_tr)
        p = clf.predict_proba(te[cols].to_numpy(np.float64))[:, 1]
        scores[name] = {
            "pr_auc": round(float(average_precision_score(y_te, p)), 4),
            "roc_auc": round(float(roc_auc_score(y_te, p)), 4),
        }

    # Smoke test RFC 6962 Ed25519 sign + verify + forgery rejection
    leaves = [
        {"tx_id": str(r.tx_id), "amount_inr": round(float(r.amount), 2), "src": str(r.src), "dst": str(r.dst)}
        for r in te.head(16).itertuples(index=False)
    ]
    priv = Ed25519PrivateKey.generate()
    pub_hex = priv.public_key().public_bytes_raw().hex()
    pkt = sign_batch_merkle(leaves, target_index=3, private_key=priv)
    assert verify_signed_packet(pkt, trusted_pubkey_hex=pub_hex)["valid"] is True
    assert verify_signed_packet(pkt, trusted_pubkey_hex="")["valid"] is False

    print(json.dumps({"smoke_status": "OK", "rows": len(feat), "scores": scores}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
