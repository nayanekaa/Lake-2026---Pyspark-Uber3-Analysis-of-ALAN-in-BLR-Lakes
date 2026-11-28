"""Tests for spatial topology and valley classification."""

import unittest
import sys
from pathlib import Path

# Ensure src/ is importable
SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from lake2026.spatial import classify_valley


class TestSpatialTopology(unittest.TestCase):
    def test_classify_valley(self):
        """Tests hydrological valley routing rules for Bengaluru's 4 major catchments."""
        # Hebbal-Nagavara (North / North-East)
        self.assertEqual(classify_valley(13.04, 77.58), "Hebbal_Nagavara_Valley")

        # Koramangala-Challaghatta (South / South-East)
        self.assertEqual(classify_valley(12.93, 77.62), "Koramangala_Challaghatta_Valley")

        # Vrishabhavathi (West / South-West)
        self.assertEqual(classify_valley(12.92, 77.52), "Vrishabhavathi_Valley")

        # Arkavathi-Suvarnamukhi (Outer catchment)
        self.assertEqual(classify_valley(12.80, 77.40), "Arkavathi_Suvarnamukhi_Valley")


if __name__ == "__main__":
    unittest.main()
