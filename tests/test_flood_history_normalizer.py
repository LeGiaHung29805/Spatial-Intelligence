import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from src.utils.flood_history_normalizer import (
    FloodHistoryValidationError,
    STATIONS,
    normalize_csv,
    normalize_history,
)


def sample_frame() -> pd.DataFrame:
    dates = pd.date_range("2026-09-19", periods=3, freq="D")
    data: dict[str, object] = {
        "datetime": dates,
        "runoff_coefficient": [0.7, 0.7, 0.7],
        "impact_score": [0, 1, 0],
        "is_event": [0, 1, 0],
        "rain_data_source": [" test ", "test", "test"],
    }
    for offset, station in enumerate(STATIONS):
        data[f"precip_{station}"] = np.array([1.0, 2.0, 3.0]) + offset
        data[f"soil_{station}"] = [0.3, 0.4, 0.5]
        data[f"soil_fatigue_{station}"] = [0.2, 0.3, 0.4]
        data[f"precip_3d_{station}"] = [999.0, 999.0, 999.0]
        data[f"precip_5d_{station}"] = [999.0, 999.0, 999.0]
        data[f"interaction_risk_{station}"] = [999.0, 999.0, 999.0]
    data.update(
        {
            "basin_rainfall_mm": [999.0, 999.0, 999.0],
            "basin_precip": [999.0, 999.0, 999.0],
            "day_of_year": [0, 0, 0],
            "sin_season": [0.0, 0.0, 0.0],
            "cos_season": [0.0, 0.0, 0.0],
        }
    )
    return pd.DataFrame(data)


class FloodHistoryNormalizerTests(unittest.TestCase):
    def test_sorts_trims_and_recomputes_deterministic_fields(self) -> None:
        frame = sample_frame().iloc[::-1].reset_index(drop=True)
        normalized, report = normalize_history(frame)

        self.assertTrue(normalized["datetime"].is_monotonic_increasing)
        self.assertEqual(normalized.loc[0, "rain_data_source"], "test")
        self.assertEqual(normalized["precip_3d_Y_TY"].tolist(), [1.0, 3.0, 6.0])
        self.assertAlmostEqual(normalized.loc[0, "basin_rainfall_mm"], 2.2)
        self.assertAlmostEqual(normalized.loc[0, "basin_precip"], 1.54)
        self.assertGreater(report["formulaCorrections"]["basin_precip"], 0)

    def test_identical_duplicate_date_is_removed(self) -> None:
        frame = sample_frame()
        frame = pd.concat([frame, frame.iloc[[1]]], ignore_index=True)
        normalized, report = normalize_history(frame)

        self.assertEqual(len(normalized), 3)
        self.assertEqual(report["identicalDuplicateDatesRemoved"], 1)

    def test_conflicting_duplicate_date_is_rejected(self) -> None:
        frame = sample_frame()
        conflicting = frame.iloc[[1]].copy()
        conflicting["precip_Y_TY"] = 123.0
        frame = pd.concat([frame, conflicting], ignore_index=True)

        with self.assertRaisesRegex(FloodHistoryValidationError, "Conflicting duplicate"):
            normalize_history(frame)

    def test_calendar_gap_is_rejected(self) -> None:
        frame = sample_frame().drop(index=1)
        with self.assertRaisesRegex(FloodHistoryValidationError, "Calendar gaps"):
            normalize_history(frame)

    def test_non_numeric_value_is_rejected(self) -> None:
        frame = sample_frame()
        frame["precip_Y_TY"] = frame["precip_Y_TY"].astype(object)
        frame.loc[0, "precip_Y_TY"] = "not-a-number"
        with self.assertRaisesRegex(FloodHistoryValidationError, "Non-numeric"):
            normalize_history(frame)

    def test_csv_write_is_idempotent(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "history.csv"
            sample_frame().to_csv(path, index=False)

            normalize_csv(path, write=True)
            second = normalize_csv(path, write=True)

            self.assertFalse(second["fileChanged"])
            self.assertEqual(second["sha256Before"], second["sha256After"])


if __name__ == "__main__":
    unittest.main()
