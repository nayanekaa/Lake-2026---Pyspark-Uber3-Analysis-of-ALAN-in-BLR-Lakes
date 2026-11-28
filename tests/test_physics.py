"""Tests for Benson-Krause physics and chemical parsing."""

import unittest
import numpy as np
import sys
from pathlib import Path

# Ensure src/ is importable
SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from lake2026.etl import benson_krause_do_sat, parse_chem_float, extract_year_month_from_title


class TestPhysicsAndETL(unittest.TestCase):
    def test_benson_krause_physics(self):
        """Validates Benson-Krause Dissolved Oxygen saturation physics."""
        # At 25.5°C, sea level DO saturation equilibrium is approx 8.2 mg/L
        # At 920m ASL, barometric pressure ratio is ~0.898, so equilibrium is ~7.38 mg/L
        do_observed = 7.38
        sat_pct = benson_krause_do_sat(do_observed, temp_c=25.5, elev_m=920.0)
        self.assertTrue(98.0 <= sat_pct <= 102.0)

        # Hypereutrophic bloom conditions (>130% DO saturation)
        sat_bloom = benson_krause_do_sat(10.5, temp_c=25.5, elev_m=920.0)
        self.assertGreater(sat_bloom, 140.0)

        # Anoxic condition
        sat_anoxic = benson_krause_do_sat(0.5, temp_c=25.5, elev_m=920.0)
        self.assertLess(sat_anoxic, 10.0)

        # Edge cases
        self.assertTrue(np.isnan(benson_krause_do_sat(np.nan)))
        self.assertTrue(np.isnan(benson_krause_do_sat(-1.0)))

    def test_parse_chem_float(self):
        """Validates chemical string parsing with EPA LOD censoring substitution."""
        # Standard values
        self.assertAlmostEqual(parse_chem_float("7.45"), 7.45, places=2)
        self.assertAlmostEqual(parse_chem_float(8.2), 8.2, places=2)

        # Censored / Below Detection Limit (BDL)
        self.assertAlmostEqual(parse_chem_float("< 0.5"), 0.5 / np.sqrt(2.0), places=4)
        self.assertAlmostEqual(parse_chem_float("BDL", lod=0.2), 0.2 / np.sqrt(2.0), places=4)

        # Missing / Dry values
        self.assertTrue(np.isnan(parse_chem_float("DRY")))
        self.assertTrue(np.isnan(parse_chem_float("NOT COLLECTED")))
        self.assertTrue(np.isnan(parse_chem_float("NIL")))
        self.assertTrue(np.isnan(parse_chem_float("-")))
        self.assertTrue(np.isnan(parse_chem_float(None)))

    def test_extract_year_month_from_title(self):
        """Validates year-month regex extraction from KSPCB PDF report titles."""
        self.assertEqual(extract_year_month_from_title("Lake_Report_OCT_2024.pdf"), "2024-10")
        self.assertEqual(extract_year_month_from_title("KSPCB_Bengaluru_Lakes_JAN_2025.pdf"), "2025-01")
        self.assertEqual(extract_year_month_from_title("Report_MAR_2026.pdf"), "2026-03")


if __name__ == "__main__":
    unittest.main()
