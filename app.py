"""
Golden-Hour Mule Reconstruction — Offline Interactive Replay Dashboard (v2.6.0)
===============================================================================
Launch locally:
  streamlit run app.py

Features:
  1. Policy Replay: Delayed Blanket Freeze vs. Real-Time RuleHeuristic vs. Binary
     ML vs. Smart 3-Role Freeze (precision, false alerts/day, INR wrongly held).
  2. Honest Ablation Explorer: compares v2.0 baseline, v2.5 hardened simulator
     (EXT_* benign traffic + slow layering + split cash-outs), and strict
     no-cashout-edge retrain.
  3. Live RFC 6962 Ed25519 Tamper & Forgery Verifier: test valid pinned key,
     +Rs 0.01 amount edit, full attacker re-sign forgery, and missing trusted key.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pandas as pd
import streamlit as st
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from src.merkle_signer import sign_batch_merkle, verify_signed_packet

ROOT = Path(__file__).resolve().parent
DEMO_PUB_PATH = ROOT / "outputs" / "v2_3" / "demo_trusted_pubkey.hex"


def _load_json(rel_path: str) -> dict | None:
    p = ROOT / rel_path
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


st.set_page_config(page_title="Golden-Hour Mule Reconstruction", layout="wide")
st.title("Golden-Hour Mule Reconstruction — Offline Replay Dashboard")
st.caption(
    "Synthetic + public-benchmark research suite (`v3.2.0`). "
    "Contains NO live bank/UPI customer data. Zenodo preprint is non-peer-reviewed."
)

tab1, tab2, tab3 = st.tabs([
    "1. Policy Comparison",
    "2. Hardened Ablation & External Benchmarks",
    "3. Live RFC 6962 Forgery Verifier",
])

with tab1:
    m25 = _load_json("outputs/v2_5/metrics_v2_5.json")
    m2 = _load_json("outputs/v2/metrics_v2.json")

    if m25:
        st.subheader("Fair Same-Timing Policy Comparison (`v2.5.0`, 10 Seeds, 0.1% Val FPR)")
        fp = m25["fair_policy_comparison_at_fpr01"]
        rows = []
        for label, key in (
            ("RuleHeuristic (Real-Time)", "RuleHeuristic_RT"),
            ("HGB_Full Binary (Real-Time)", "HGB_Full_Binary_RT"),
            ("HGB_Full Smart 3-Role (Real-Time)", "HGB_Full_Smart_RT"),
        ):
            p = fp[key]
            rows.append({
                "Policy": label,
                "Value Saved %": round(p["value_saved_pct"]["mean"], 2),
                "Sinks Frozen %": round(p["sinks_frozen_pct"]["mean"], 2),
                "Precision": round(p["precision"]["mean"], 3),
                "False Alerts / Day": round(p["false_alerts_per_day"]["mean"], 1),
                "INR Wrongly Held / Day": round(p["inr_wrongly_held_per_day"]["mean"], 0),
                "Median Delay (s)": round(p["median_detect_delay_s"]["mean"], 0),
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True)

        st.markdown("#### Delayed Post-Complaint Blanket Freeze Reference")
        blanket = m25["delayed_blanket_retention_pct"]
        b_df = pd.DataFrame([
            {"Delay (min)": int(d), "Interceptable Value (%)": blanket[d]["mean"]}
            for d in ("15", "30", "60", "180")
        ]).set_index("Delay (min)")
        st.bar_chart(b_df)
    else:
        st.warning("`outputs/v2_5/metrics_v2_5.json` not found. Run `python run_v2_5.py` first.")

    if m2:
        st.markdown("#### Innocent-Sink Guard Threshold Explorer (`v2.0.0`, 5 Seeds)")
        sweep = m2["sink_guard_threshold_sweep_std"]
        thr_choice = st.select_slider("`sink_prob_thr`", options=["0.2", "0.35", "0.5", "0.65", "0.8"], value="0.5")
        row = sweep[thr_choice]
        c1, c2, c3 = st.columns(3)
        c1.metric("Smart Value Saved %", f"{row['value_saved_pct']['mean']:.2f}%")
        c2.metric("Innocent Sinks Frozen %", f"{row['sinks_frozen_pct']['mean']:.2f}%")
        c3.metric("Benign Full-Freeze FPR %", f"{row['benign_fpr_pct']['mean']:.2f}%")

with tab2:
    if m25:
        st.subheader("Hardened Standard World — 4-Way Feature Ablation (`v2.5.0`, 10 Seeds)")
        ab_rows = []
        for k in ("RuleHeuristic", "HGB_Flat", "HGB_FlatTemp", "HGB_FlatGraph", "HGB_Full", "RF_Full"):
            r = m25["hardened_std_4way_ablation"][k]
            ab_rows.append({
                "Model": k,
                "PR-AUC": r["pr_auc"]["mean"],
                "ROC-AUC": r["roc_auc"]["mean"],
                "Recall @ 0.1% FPR": r["rec_fpr01"]["mean"],
            })
        st.dataframe(pd.DataFrame(ab_rows), use_container_width=True)

        st.subheader("Strict No-Cashout-Edge Retrain (`is_cashout == 1` dropped everywhere)")
        nc_rows = []
        for k in ("HGB_Flat", "HGB_Full", "RF_Full"):
            r = m25["no_cashout_edge_retrain"][k]
            nc_rows.append({"Model": k, "PR-AUC": r["pr_auc"]["mean"], "ROC-AUC": r["roc_auc"]["mean"], "Recall @ 0.1% FPR": r["rec_fpr01"]["mean"]})
        st.dataframe(pd.DataFrame(nc_rows), use_container_width=True)

    ext_md = ROOT / "outputs" / "v2_2" / "external_1500k_summary.md"
    if ext_md.exists():
        st.markdown("---")
        st.markdown(ext_md.read_text(encoding="utf-8"))

with tab3:
    st.subheader("Live RFC 6962 Ed25519 Signed Merkle Verification & Attack Demo")
    pkt = _load_json("outputs/v2_3/v3_signed_merkle_packet.json")
    if not pkt:
        st.warning("Run `python -m src.merkle_signer --generate-demo` first.")
    else:
        st.info(
            f"Batch: **{pkt['batch_n_records']}** tx | Disclosed: **`{pkt['disclosed_record']['tx_id']}`** "
            f"(Rs **{pkt['disclosed_record']['amount_inr']:.2f}**) | Undisclosed private: **{pkt['undisclosed_records_count']}** | "
            f"Proof steps: **{len(pkt['inclusion_proof'])}**"
        )
        mode = st.radio(
            "Select verification scenario:",
            [
                "Original packet + pinned trusted Ed25519 key",
                "1-paisa tamper (+Rs 0.01 amount edit)",
                "Attacker full re-sign forgery (+Rs 50,000 with attacker key)",
                "Missing external trusted key (must reject)",
            ],
        )
        test_pkt = copy.deepcopy(pkt)
        trusted_key = DEMO_PUB_PATH.read_text(encoding="utf-8").strip() if DEMO_PUB_PATH.exists() else ""
        if mode == "1-paisa tamper (+Rs 0.01 amount edit)":
            test_pkt["disclosed_record"]["amount_inr"] = round(float(test_pkt["disclosed_record"]["amount_inr"]) + 0.01, 2)
        elif mode == "Attacker full re-sign forgery (+Rs 50,000 with attacker key)":
            atk_priv = Ed25519PrivateKey.generate()
            forged_leaf = copy.deepcopy(test_pkt["disclosed_record"])
            forged_leaf["amount_inr"] = round(float(forged_leaf["amount_inr"]) + 50000.0, 2)
            test_pkt = sign_batch_merkle([forged_leaf], target_index=0, private_key=atk_priv, issued_utc=pkt["issued_utc"])
        elif mode == "Missing external trusted key (must reject)":
            trusted_key = ""

        res = verify_signed_packet(test_pkt, trusted_pubkey_hex=trusted_key)
        if res.get("valid"):
            st.success("VERIFIED — authentic signature (against pinned key) and valid RFC 6962 inclusion proof.")
        else:
            st.error("REJECTED — forgery, tampering, or missing trusted key caught!")
        st.json(res)
