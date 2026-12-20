"""
Tamper-Evident DFIR Evidence Packet Exporter & Verifier
=======================================================
Converts any flagged multi-hop fraud case into:
  1. JSON evidence packet with SHA-256 hash-chained UTC timeline events,
     subgraph topology, smart-freeze role actions, and plain-English Shapley
     reason codes.
  2. Investigator-ready Markdown case brief.
  3. Built-in verify_hash_chain() function proving even a 1-character edit
     invalidates the hash chain (technical tamper detection).
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

import pandas as pd


def _iso_utc(epoch_s: int) -> str:
    return datetime.fromtimestamp(int(epoch_s), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256_canonical(obj: dict) -> str:
    payload = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def build_hash_chain(events: List[dict]) -> Tuple[List[dict], str]:
    """Attach sequential prev_hash and event_hash fields forming a SHA-256 chain."""
    chain = []
    prev = "0" * 64
    for idx, ev in enumerate(events):
        body = {
            "seq": idx + 1,
            "prev_hash": prev,
            "event": ev,
        }
        digest = _sha256_canonical(body)
        entry = dict(body)
        entry["event_hash"] = digest
        chain.append(entry)
        prev = digest
    return chain, prev


def verify_hash_chain(chain: List[dict], expected_head: str | None = None) -> dict:
    """Recompute every link in the chain to detect any post-export modification."""
    prev = "0" * 64
    for idx, entry in enumerate(chain):
        if entry.get("seq") != idx + 1:
            return {"valid": False, "failed_seq": idx + 1, "reason": "Sequence mismatch"}
        if entry.get("prev_hash") != prev:
            return {"valid": False, "failed_seq": idx + 1, "reason": "prev_hash mismatch"}
        body = {
            "seq": entry["seq"],
            "prev_hash": entry["prev_hash"],
            "event": entry["event"],
        }
        recomputed = _sha256_canonical(body)
        if recomputed != entry.get("event_hash"):
            return {"valid": False, "failed_seq": idx + 1, "reason": "event_hash tampered"}
        prev = recomputed
    if expected_head is not None and prev != expected_head:
        return {"valid": False, "failed_seq": len(chain), "reason": "head digest mismatch"}
    return {"valid": True, "n_events": len(chain), "head_hash": prev}


def export_case_packet(
    case_id: str,
    case_txs: pd.DataFrame,
    case_meta: dict,
    role_decisions: Dict[str, str],
    shap_explanation: dict,
    out_dir: Path,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    df_c = case_txs.sort_values(["timestamp", "tx_id"]).reset_index(drop=True)

    events = []
    for row in df_c.itertuples(index=False):
        events.append(
            {
                "tx_id": row.tx_id,
                "utc_time": _iso_utc(row.timestamp),
                "epoch_s": int(row.timestamp),
                "hop_num": int(row.hop_num),
                "src": row.src,
                "src_bank": row.src_bank,
                "dst": row.dst,
                "dst_bank": row.dst_bank,
                "amount_inr": round(float(row.amount), 2),
                "is_cashout_exit": bool(row.is_cashout),
                "dst_policy_action": role_decisions.get(row.dst, "REVIEW"),
            }
        )

    chain, head_hash = build_hash_chain(events)
    verif = verify_hash_chain(chain, expected_head=head_hash)

    # Tamper self-test on a cloned copy (proves integrity check catches edits!)
    tampered = json.loads(json.dumps(chain))
    if tampered:
        tampered[0]["event"]["amount_inr"] = round(tampered[0]["event"]["amount_inr"] + 0.01, 2)
    tamper_test = verify_hash_chain(tampered, expected_head=head_hash)

    packet = {
        "schema_version": "1.0",
        "case_id": case_id,
        "typology": case_meta.get("typology", "unknown"),
        "adaptive_stealth": bool(case_meta.get("adaptive_stealth", 0)),
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "n_hops": len(events),
            "victim": case_meta.get("victim"),
            "layer1_relay": case_meta.get("l1_relay"),
            "relay_mules": case_meta.get("relay_mules", []),
            "innocent_sinks": case_meta.get("innocent_sinks", []),
            "total_flow_inr": round(float(df_c["amount"].sum()), 2),
        },
        "explainability": shap_explanation,
        "integrity": {
            "algorithm": "SHA-256 hash chain",
            "head_hash": head_hash,
            "verification_passed": verif["valid"],
            "tamper_test_detected": not tamper_test["valid"],
        },
        "timeline_hash_chain": chain,
    }

    json_path = out_dir / f"{case_id}_dfir_packet.json"
    md_path = out_dir / f"{case_id}_case_brief.md"

    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(packet, f, indent=2)

    # Build clean investigator Markdown brief
    lines = [
        f"# DFIR Evidence Brief — `{case_id}`",
        "",
        f"- **Typology:** `{packet['typology']}`",
        f"- **Victim:** `{packet['summary']['victim']}` | **Layer-1 Relay:** `{packet['summary']['layer1_relay']}`",
        f"- **Relay Mules:** {', '.join(f'`{m}`' for m in packet['summary']['relay_mules'])}",
        f"- **Innocent Sinks Identified:** {', '.join(f'`{s}`' for s in packet['summary']['innocent_sinks']) or 'None'}",
        f"- **SHA-256 Chain Head:** `{head_hash}`",
        f"- **Integrity Verified:** `{verif['valid']}` | **1-Paisa Tamper Detected:** `{not tamper_test['valid']}`",
        "",
        "## Chronological Hop Timeline (UTC)",
        "",
        "| # | UTC Time | Tx ID | Route (Banks) | Amount (INR) | Policy Action | Event Hash (prefix) |",
        "| :---: | :--- | :--- | :--- | ---: | :--- | :--- |",
    ]
    for entry in chain:
        ev = entry["event"]
        lines.append(
            f"| {entry['seq']} | `{ev['utc_time']}` | `{ev['tx_id']}` | "
            f"`{ev['src']}` ({ev['src_bank']}) -> `{ev['dst']}` ({ev['dst_bank']}) | "
            f"{ev['amount_inr']:,.2f} | **{ev['dst_policy_action']}** | `{entry['event_hash'][:12]}...` |"
        )

    lines.extend(
        [
            "",
            "## Top Plain-English Explainability Triggers (Shapley Attribution)",
            "",
            f"- **Flagged Transaction:** `{shap_explanation.get('tx_id')}` | **Base Rate:** `{shap_explanation.get('base_value', 0):.4f}` -> **Model Risk Score:** `{shap_explanation.get('pred_value', 0):.4f}`",
            "",
            "| Rank | Reason Code | Feature Value | Shapley Contribution |",
            "| :---: | :--- | ---: | ---: |",
        ]
    )
    for r_idx, item in enumerate(shap_explanation.get("top_reasons", [])[:6], start=1):
        lines.append(
            f"| {r_idx} | {item['label']} (`{item['feature']}`) | {item['value']:.4f} | {item['shapley_contribution']:+.5f} |"
        )

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {
        "json_path": str(json_path),
        "md_path": str(md_path),
        "head_hash": head_hash,
        "verification_passed": verif["valid"],
        "tamper_test_detected": not tamper_test["valid"],
    }
