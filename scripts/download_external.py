"""
External Benchmark Provenance & SHA-256 Checksum Verifier (v2.6.0)
==================================================================
Third-party public datasets (PaySim CC BY-SA 4.0 and IBM AML CDLA-Sharing-1.0)
are NEVER redistributed inside this repository. Place downloaded CSV slices in
`data/external/` and run this script to verify exact SHA-256 prefixes and byte
sizes used in our published benchmarks (`outputs/external/` and `outputs/v2_2/`).

Usage:
  python scripts/download_external.py --verify
  python scripts/download_external.py --instructions
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
EXT_DIR = ROOT / "data" / "external"

EXPECTED_FILES: List[Dict[str, object]] = [
    {
        "name": "PS_20174392719_1491204439457_log_sample.csv",
        "dataset": "PaySim 500k slice",
        "license": "CC BY-SA 4.0",
        "bytes": 38466216,
        "sha256_prefix": "bd148fe2a90f6be3",
        "source": "Kaggle PaySim (Lopez-Rojas et al., 2016) — first 500,000 rows",
    },
    {
        "name": "HI-Small_Trans_sample.csv",
        "dataset": "IBM AML HI-Small 500k slice",
        "license": "CDLA-Sharing-1.0",
        "bytes": 48363862,
        "sha256_prefix": "fc50a35561cdd662",
        "source": "IBM Transactions for Anti-Money Laundering (Altman et al., 2023) — first 500,000 rows",
    },
    {
        "name": "PS_20174392719_1491204439457_log_1500k.csv",
        "dataset": "PaySim 1.5M slice",
        "license": "CC BY-SA 4.0",
        "bytes": 115655914,
        "sha256_prefix": "d039978e31f352c3",
        "source": "Kaggle PaySim (Lopez-Rojas et al., 2016) — first 1,500,000 rows",
    },
    {
        "name": "HI-Small_Trans_1500k.csv",
        "dataset": "IBM AML HI-Small 1.5M slice",
        "license": "CDLA-Sharing-1.0",
        "bytes": 142723416,
        "sha256_prefix": "92e1f4c0280b8186",
        "source": "IBM Transactions for Anti-Money Laundering (Altman et al., 2023) — first 1,500,000 rows",
    },
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_local_slices(ext_dir: Path = EXT_DIR) -> int:
    results = []
    any_mismatch = False
    for spec in EXPECTED_FILES:
        fpath = ext_dir / str(spec["name"])
        if not fpath.exists():
            results.append({"file": spec["name"], "status": "MISSING", "expected_prefix": spec["sha256_prefix"]})
            continue
        actual_bytes = fpath.stat().st_size
        actual_sha = sha256_file(fpath)
        ok = (actual_bytes == int(spec["bytes"])) and actual_sha.startswith(str(spec["sha256_prefix"]))
        if not ok:
            any_mismatch = True
        results.append(
            {
                "file": spec["name"],
                "status": "OK" if ok else "MISMATCH",
                "bytes": actual_bytes,
                "expected_bytes": spec["bytes"],
                "sha256_prefix": actual_sha[:16],
                "expected_prefix": spec["sha256_prefix"],
            }
        )
    print(json.dumps(results, indent=2))
    return 2 if any_mismatch else 0


def print_instructions() -> int:
    print("External Dataset Download Instructions (no redistribution by this repo):")
    print("  1. PaySim (CC BY-SA 4.0): https://www.kaggle.com/datasets/ealaxi/paysim1")
    print("     Save header + first 500,000 rows as data/external/PS_20174392719_1491204439457_log_sample.csv")
    print("     Save header + first 1,500,000 rows as data/external/PS_20174392719_1491204439457_log_1500k.csv")
    print("  2. IBM AML HI-Small (CDLA-Sharing-1.0): https://www.kaggle.com/datasets/ealtman2019/ibm-transactions-for-anti-money-laundering-aml")
    print("     Save header + first 500,000 rows as data/external/HI-Small_Trans_sample.csv")
    print("     Save header + first 1,500,000 rows as data/external/HI-Small_Trans_1500k.csv")
    print("\nThen verify checksums:")
    print("  python scripts/download_external.py --verify")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify external benchmark CSV checksums.")
    parser.add_argument("--verify", action="store_true", help="Verify SHA-256 prefixes of local slices in data/external/.")
    parser.add_argument("--instructions", action="store_true", help="Print official download & slicing instructions.")
    args = parser.parse_args()
    if args.instructions:
        return print_instructions()
    return verify_local_slices()


if __name__ == "__main__":
    raise SystemExit(main())
