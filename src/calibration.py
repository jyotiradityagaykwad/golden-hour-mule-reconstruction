"""
Public-Statistic Calibration Profile (Day 1 — v2.1.0)
=====================================================
Grounds synthetic simulation parameters in publicly reported macro aggregates
from NPCI (UPI Product Statistics, Apr–Nov 2026) and qualitative operational
reporting windows from MHA/I4C CFCFRMS (1930 helpline).

IMPORTANT SCIENTIFIC DISCLAIMER:
  This module provides *macro-calibrated synthetic sampling distributions* —
  NOT real bank microdata or customer-level empirical fits. It never alters
  the archived v2.0.0 benchmark outputs in `outputs/v2/`.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import numpy as np

# Official NPCI monthly UPI statistics (2026; values in ₹ Crore, volumes in Millions)
# Derived mean ticket size = (value_cr * 1e7) / (volume_mn * 1e6) = (value_cr * 10) / volume_mn
NPCI_MONTHLY_2026 = [
    {"month": "2026-04", "volume_mn": 22346.80, "value_cr": 2902988.05},
    {"month": "2026-05", "volume_mn": 23201.93, "value_cr": 2990424.21},
    {"month": "2026-06", "volume_mn": 22716.07, "value_cr": 2892138.67},
    {"month": "2026-07", "volume_mn": 23658.35, "value_cr": 2987880.49},
    {"month": "2026-08", "volume_mn": 24508.96, "value_cr": 2982355.95},
    {"month": "2026-09", "volume_mn": 24068.38, "value_cr": 2937396.67},
    {"month": "2026-10", "volume_mn": 25466.70, "value_cr": 3152929.46},
    {"month": "2026-11", "volume_mn": 24715.00, "value_cr": 3112916.56},
]

# Qualitative macro target bands (NPCI 2026 / PIB FY 2025-26)
CALIBRATION_TARGETS = {
    "source": "NPCI UPI Product Statistics (Apr–Nov 2026); PIB FY 2025–26 summary",
    "p2m_volume_share_min": 0.60,
    "target_p2m_share": 0.62,
    "avg_ticket_inr_lo": 1200.0,
    "avg_ticket_inr_hi": 1300.0,
    "note": "Macro-level calibration only; zero real account-level microdata.",
}

# Realistic 24-hour Indian retail UPI diurnal weights (00:00–23:00 IST)
_RAW_DIURNAL = np.array(
    [
        0.012, 0.008, 0.006, 0.005, 0.006, 0.012,  # 00–05 (overnight trough)
        0.025, 0.042, 0.056, 0.062, 0.060, 0.058,  # 06–11 (morning commute/retail)
        0.064, 0.056, 0.048, 0.047, 0.055, 0.068,  # 12–17 (lunch + afternoon)
        0.080, 0.082, 0.069, 0.045, 0.022, 0.013,  # 18–23 (evening peak -> taper)
    ],
    dtype=np.float64,
)
UPI_DIURNAL_PROBS = _RAW_DIURNAL / _RAW_DIURNAL.sum()


def compute_npci_avg_tickets() -> Dict[str, float]:
    """Compute exact implied INR average ticket size for each NPCI 2026 month."""
    out = {}
    for row in NPCI_MONTHLY_2026:
        avg_inr = (row["value_cr"] * 10.0) / row["volume_mn"]
        out[row["month"]] = round(avg_inr, 2)
    return out


def sample_ist_hour_offset(rng: np.random.Generator, n: int = 1) -> np.ndarray:
    """Sample seconds-within-day offsets following the 24h retail diurnal profile."""
    hours = rng.choice(24, size=n, p=UPI_DIURNAL_PROBS)
    sec_in_hour = rng.integers(0, 3600, size=n)
    return hours * 3600 + sec_in_hour


def sample_p2m_amount(rng: np.random.Generator, n: int = 1) -> np.ndarray:
    """Sample P2M retail merchant amounts (dominated by small kirana/food/transit tickets)."""
    # Lognormal clipped to realistic UPI retail bounds [₹10, ₹50,000]
    vals = rng.lognormal(mean=5.55, sigma=0.95, size=n)
    return np.round(np.clip(vals, 10.0, 50000.0), 2)


def sample_p2p_amount(rng: np.random.Generator, n: int = 1, heavy_tail_prob: float = 0.03) -> np.ndarray:
    """Sample P2P transfers with a realistic heavy tail (rent, tuition, family support)."""
    base = rng.lognormal(mean=6.80, sigma=0.95, size=n)
    tail_mask = rng.random(size=n) < heavy_tail_prob
    tail_vals = rng.uniform(10000.0, 75000.0, size=n)
    vals = np.where(tail_mask, tail_vals, base)
    return np.round(np.clip(vals, 20.0, 100000.0), 2)


def sample_complaint_delay_seconds(rng: np.random.Generator, n: int = 1) -> np.ndarray:
    """
    Right-skewed victim-to-1930/CFCFRMS reporting delay distribution (seconds).
    Models a mix of fast Golden-Hour callers (10–60 min) and delayed discovery (2–24 h).
    """
    # Lognormal centered near ~52 min (median ~3,120 s) with tail to 24 h (86,400 s)
    secs = rng.lognormal(mean=8.05, sigma=1.05, size=n)
    return np.round(np.clip(secs, 300.0, 86400.0), 1)


def sample_analyst_review_delay_seconds(rng: np.random.Generator, n: int = 1) -> np.ndarray:
    """Simulated human analyst triage delay for STAY_OPEN_TARGETED_LIEN cases (seconds)."""
    secs = rng.lognormal(mean=5.55, sigma=0.70, size=n)  # median ~4.3 min
    return np.round(np.clip(secs, 60.0, 3600.0), 1)


def audit_calibration(seed: int = 42, n_samples: int = 100_000) -> dict:
    """Verify that sampled synthetic traffic aligns with NPCI macro targets."""
    rng = np.random.default_rng(seed)
    p2m_share = CALIBRATION_TARGETS["target_p2m_share"]
    is_p2m = rng.random(n_samples) < p2m_share
    n_p2m = int(is_p2m.sum())
    n_p2p = n_samples - n_p2m

    p2m_amt = sample_p2m_amount(rng, n_p2m)
    p2p_amt = sample_p2p_amount(rng, n_p2p)
    all_amt = np.concatenate([p2m_amt, p2p_amt])

    offsets = sample_ist_hour_offset(rng, n_samples)
    hours = offsets // 3600
    overnight_share = float(((hours >= 0) & (hours < 6)).mean())
    evening_share = float(((hours >= 18) & (hours < 22)).mean())

    delays_min = sample_complaint_delay_seconds(rng, 20_000) / 60.0
    review_min = sample_analyst_review_delay_seconds(rng, 20_000) / 60.0

    monthly = compute_npci_avg_tickets()
    npci_mean_inr = float(np.mean(list(monthly.values())))

    return {
        "version": "v2.1.0",
        "disclaimer": CALIBRATION_TARGETS["note"],
        "npci_reference": {
            "source": CALIBRATION_TARGETS["source"],
            "monthly_avg_ticket_inr": monthly,
            "mean_avg_ticket_inr": round(npci_mean_inr, 2),
        },
        "simulated_check": {
            "seed": seed,
            "n_samples": n_samples,
            "p2m_volume_share": round(n_p2m / n_samples, 4),
            "p2m_mean_inr": round(float(p2m_amt.mean()), 2),
            "p2m_median_inr": round(float(np.median(p2m_amt)), 2),
            "p2p_mean_inr": round(float(p2p_amt.mean()), 2),
            "p2p_median_inr": round(float(np.median(p2p_amt)), 2),
            "blended_mean_inr": round(float(all_amt.mean()), 2),
            "blended_median_inr": round(float(np.median(all_amt)), 2),
            "overnight_00_05_share": round(overnight_share, 4),
            "evening_18_21_share": round(evening_share, 4),
        },
        "reporting_delay_minutes": {
            "p10": round(float(np.percentile(delays_min, 10)), 1),
            "p25": round(float(np.percentile(delays_min, 25)), 1),
            "p50": round(float(np.percentile(delays_min, 50)), 1),
            "p75": round(float(np.percentile(delays_min, 75)), 1),
            "p90": round(float(np.percentile(delays_min, 90)), 1),
            "within_60m_frac": round(float((delays_min <= 60.0).mean()), 4),
            "within_180m_frac": round(float((delays_min <= 180.0).mean()), 4),
        },
        "analyst_review_delay_minutes": {
            "p50": round(float(np.percentile(review_min, 50)), 1),
            "p90": round(float(np.percentile(review_min, 90)), 1),
        },
    }


def main() -> None:
    res = audit_calibration(seed=42, n_samples=100_000)
    out_dir = Path("outputs/v2_1")
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "calibration_audit.json"
    json_path.write_text(json.dumps(res, indent=2), encoding="utf-8")

    sc = res["simulated_check"]
    rd = res["reporting_delay_minutes"]
    md = "\n".join(
        [
            "# Calibration Audit (Day 1 — v2.1.0)",
            "",
            f"> **Source:** {res['npci_reference']['source']}  ",
            f"> **Scope:** {res['disclaimer']}",
            "",
            "| Metric | Reference Target | Calibrated Sampler (100k draws) |",
            "| :--- | :---: | :---: |",
            f"| Blended Mean Ticket Size (INR) | Rs {res['npci_reference']['mean_avg_ticket_inr']:.2f} (band 1200–1300) | Rs {sc['blended_mean_inr']:.2f} |",
            f"| P2M Volume Share | >= 60.0% | {sc['p2m_volume_share']*100:.1f}% |",
            f"| P2M Median / Mean (INR) | — | Rs {sc['p2m_median_inr']:.2f} / Rs {sc['p2m_mean_inr']:.2f} |",
            f"| P2P Median / Mean (INR) | — | Rs {sc['p2p_median_inr']:.2f} / Rs {sc['p2p_mean_inr']:.2f} |",
            f"| Overnight (00–05h) vs Evening (18–21h) | Evening >> Overnight | {sc['overnight_00_05_share']*100:.1f}% vs {sc['evening_18_21_share']*100:.1f}% |",
            f"| Complaint Delay p25 / p50 / p90 (min) | Right-skewed Golden Hour | {rd['p25']} / {rd['p50']} / {rd['p90']} min |",
            f"| Complaints Logged <= 60 min / <= 180 min | Partial Golden-Hour coverage | {rd['within_60m_frac']*100:.1f}% / {rd['within_180m_frac']*100:.1f}% |",
            "",
        ]
    )
    (out_dir / "calibration_summary.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
