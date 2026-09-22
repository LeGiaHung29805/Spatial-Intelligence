import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

from src.module2_prediction.demo_flood_scenario import (
    DemoScenarioError,
    get_data_quality,
    reset_demo_history,
    run_demo_scenario,
    scs_curve_number_runoff,
)
from src.utils.flood_history_normalizer import STATIONS, sha256


def sample_history() -> pd.DataFrame:
    dates = pd.date_range("2026-09-19", periods=3, freq="D")
    data: dict[str, object] = {
        "datetime": dates,
        "runoff_coefficient": [0.7, 0.7, 0.7],
        "impact_score": [0.0, 0.0, 0.0],
        "is_event": [0.0, 0.0, np.nan],
        "adjusted_curve_number": [85.0, 86.0, 87.0],
        "catchment_area_km2": [188.7, 188.7, 188.7],
        "effective_rainfall_mm": [0.0, 0.0, 0.0],
        "runoff_volume_m3": [0.0, 0.0, 0.0],
        "runoff_mean_discharge_m3s": [0.0, 0.0, 0.0],
        "direct_runoff_peak_m3s": [0.0, 0.0, 0.0],
        "hydrologic_discharge_proxy_peak_m3s": [0.0, 0.0, 0.0],
        "water_index_legacy": [0.0, 0.0, 0.0],
        "hydrology_method": ["SCS", "SCS", "SCS"],
        "stage_proxy_method": ["PROXY", "PROXY", "PROXY"],
        "stage_response_proxy_max_0_1": [0.0, 0.0, 0.0],
        "stage_response_proxy_end_0_1": [0.0, 0.0, 0.0],
        "stage_response_proxy_mean_0_1": [0.0, 0.0, 0.0],
        "stage_proxy_peak_hour_local": [0.0, 0.0, 0.0],
        "stage_proxy_training_weight": [0.0, 0.0, 0.0],
        "stage_proxy_evaluation_eligible": ["NO", "NO", "NO"],
        "rain_data_source": ["OBS", "OBS", "OBS"],
        "rain_recovery_status": ["OK", "OK", "OK"],
        "rain_quality_flag": ["OK", "OK", "OK"],
        "rain_training_eligible": [1.0, 1.0, 1.0],
        "rain_training_weight": [1.0, 1.0, 1.0],
        "basin_rainfall_mm": [0.0, 0.0, 0.0],
        "basin_precip": [0.0, 0.0, 0.0],
        "day_of_year": [0.0, 0.0, 0.0],
        "sin_season": [0.0, 0.0, 0.0],
        "cos_season": [0.0, 0.0, 0.0],
    }
    for offset, station in enumerate(STATIONS):
        data[f"precip_{station}"] = np.array([0.0, 10.0, 20.0]) + offset
        data[f"soil_{station}"] = [0.4, 0.5, 0.6]
        data[f"soil_fatigue_{station}"] = [0.4, 0.5, 0.6]
        data[f"precip_3d_{station}"] = [0.0, 0.0, 0.0]
        data[f"precip_5d_{station}"] = [0.0, 0.0, 0.0]
        data[f"interaction_risk_{station}"] = [0.0, 0.0, 0.0]
    return pd.DataFrame(data)


class DemoFloodScenarioTests(unittest.TestCase):
    def test_scs_cn_runoff_has_initial_abstraction_and_is_monotonic(self) -> None:
        self.assertEqual(scs_curve_number_runoff(2.0, 85.0), 0.0)
        self.assertGreater(
            scs_curve_number_runoff(100.0, 85.0),
            scs_curve_number_runoff(50.0, 85.0),
        )

    def test_reset_and_scenario_never_modify_canonical(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            canonical = root / "flood_full_history.csv"
            demo = root / "flood_full_history_demo.csv"
            sample_history().to_csv(canonical, index=False)
            original_hash = sha256(canonical)

            reset = reset_demo_history(canonical, demo)
            self.assertTrue(reset["canonicalUnchanged"])
            self.assertTrue(demo.exists())

            result = run_demo_scenario(
                {
                    "scenarioName": "Mưa lớn",
                    "baselineDate": "2026-09-20",
                    "rainYTyMm": 120,
                    "rainSangMaSaoMm": 90,
                    "rainTrinhTuongMm": 70,
                    "rainBatXatMm": 60,
                    "soilSaturationPct": 80,
                    "durationHours": 6,
                },
                canonical,
                demo,
            )

            self.assertEqual(sha256(canonical), original_hash)
            self.assertEqual(result["stageSource"], "DEMO_STAGE_PROXY_UNCALIBRATED")
            self.assertFalse(result["trainingEligible"])
            self.assertGreater(result["effectiveRainfallMm"], 0)
            stored = pd.read_csv(demo)
            self.assertEqual(len(stored), 3)
            self.assertEqual(stored["datetime"].nunique(), 3)
            row = stored.loc[stored["datetime"] == "2026-09-20"].iloc[0]
            self.assertEqual(row["rain_quality_flag"], "DEMO_ONLY_NOT_FOR_TRAINING")
            self.assertEqual(row["rain_training_eligible"], 0)

    def test_quality_contract_and_invalid_request(self) -> None:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            canonical = root / "history.csv"
            demo = root / "demo.csv"
            sample_history().to_csv(canonical, index=False)
            quality = get_data_quality(canonical, demo)
            self.assertEqual(quality["duplicateDateCount"], 0)
            self.assertTrue(quality["suitableForDemoBaseline"])
            with self.assertRaises(DemoScenarioError):
                run_demo_scenario({"scenarioName": "Thiếu mưa"}, canonical, demo)


if __name__ == "__main__":
    unittest.main()
