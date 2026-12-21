"""Unit tests for the Day 1 (v2.1.0) public-statistic calibration module."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.calibration import (
    CALIBRATION_TARGETS,
    UPI_DIURNAL_PROBS,
    audit_calibration,
    compute_npci_avg_tickets,
)


class TestCalibrationProfile(unittest.TestCase):
    def test_diurnal_distribution_valid(self):
        self.assertEqual(len(UPI_DIURNAL_PROBS), 24)
        self.assertAlmostEqual(float(UPI_DIURNAL_PROBS.sum()), 1.0, places=10)
        overnight_avg = float(UPI_DIURNAL_PROBS[0:6].mean())
        evening_avg = float(UPI_DIURNAL_PROBS[18:22].mean())
        self.assertGreater(evening_avg, overnight_avg * 5.0)

    def test_npci_reference_ticket_band(self):
        monthly = compute_npci_avg_tickets()
        self.assertGreaterEqual(len(monthly), 8)
        for month, val in monthly.items():
            self.assertGreaterEqual(val, 1200.0, f"{month} ticket below band: {val}")
            self.assertLessEqual(val, 1310.0, f"{month} ticket above band: {val}")

    def test_calibration_deterministic_and_aligned(self):
        a = audit_calibration(seed=42, n_samples=40_000)
        b = audit_calibration(seed=42, n_samples=40_000)
        self.assertEqual(a, b)

        sc = a["simulated_check"]
        self.assertGreaterEqual(sc["p2m_volume_share"], CALIBRATION_TARGETS["p2m_volume_share_min"])
        # Blended mean should sit closely around NPCI's ~₹1,200–₹1,300 macro average
        self.assertGreaterEqual(sc["blended_mean_inr"], 1150.0)
        self.assertLessEqual(sc["blended_mean_inr"], 1380.0)
        self.assertGreater(sc["evening_18_21_share"], sc["overnight_00_05_share"] * 3.0)

    def test_reporting_delay_right_skewed(self):
        rd = audit_calibration(seed=42, n_samples=20_000)["reporting_delay_minutes"]
        self.assertLess(rd["p10"], rd["p25"])
        self.assertLess(rd["p25"], rd["p50"])
        self.assertLess(rd["p50"], rd["p75"])
        self.assertLess(rd["p75"], rd["p90"])
        self.assertGreater(rd["within_60m_frac"], 0.30)
        self.assertLess(rd["within_60m_frac"], 0.80)


if __name__ == "__main__":
    unittest.main()
