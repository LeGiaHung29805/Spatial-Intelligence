"""Isolated flood-demo sandbox built from the canonical daily history.

The module never writes to ``flood_full_history.csv``.  SCS-CN is used only
for a rainfall/runoff preview; the resulting water level is an explicitly
uncalibrated stage proxy for exercising the PostGIS impact layer.
"""

from __future__ import annotations

import os
from pathlib import Path
from threading import Lock
from typing import Any, Mapping
from uuid import uuid4

import numpy as np
import pandas as pd

from src.utils.flood_history_normalizer import (
    STATIONS,
    STATION_WEIGHTS,
    normalize_history,
    sha256,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CANONICAL_HISTORY = PROJECT_ROOT / "data" / "processed" / "flood_full_history.csv"
DEMO_HISTORY = PROJECT_ROOT / "data" / "processed" / "flood_full_history_demo.csv"

STATION_REQUEST_FIELDS = {
    "Y_TY": "rainYTyMm",
    "SANG_MA_SAO": "rainSangMaSaoMm",
    "TRINH_TUONG": "rainTrinhTuongMm",
    "BAT_XAT": "rainBatXatMm",
}

STAGE_SOURCE = "DEMO_STAGE_PROXY_UNCALIBRATED"
HYDROLOGY_ENGINE = "SCS_CN_V1"
BASE_STAGE_M = 78.0
_DEMO_LOCK = Lock()


class DemoScenarioError(ValueError):
    """Raised when a demo request cannot be evaluated safely."""


def _read_validated(path: Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    if not path.exists():
        raise DemoScenarioError(f"Không tìm thấy dữ liệu: {path}")
    source = pd.read_csv(path, low_memory=False, float_precision="round_trip")
    return normalize_history(source, expected_columns=source.columns.tolist())


def _write_atomic(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    frame.to_csv(
        temporary,
        index=False,
        date_format="%Y-%m-%d",
        float_format="%.17g",
        lineterminator="\n",
    )
    os.replace(temporary, path)


def reset_demo_history(
    canonical_path: Path = CANONICAL_HISTORY,
    demo_path: Path = DEMO_HISTORY,
) -> dict[str, Any]:
    """Recreate the demo copy after validating the canonical source."""

    with _DEMO_LOCK:
        canonical, report = _read_validated(canonical_path)
        canonical_hash = sha256(canonical_path)
        _write_atomic(canonical, demo_path)
        return {
            "message": "Đã khôi phục dữ liệu sandbox từ lịch sử chuẩn.",
            "demoPath": str(demo_path),
            "rowCount": int(len(canonical)),
            "firstDate": report["dateStart"],
            "lastDate": report["dateEnd"],
            "canonicalSha256": canonical_hash,
            "canonicalUnchanged": sha256(canonical_path) == canonical_hash,
            "stageSource": STAGE_SOURCE,
        }


def get_data_quality(
    canonical_path: Path = CANONICAL_HISTORY,
    demo_path: Path = DEMO_HISTORY,
) -> dict[str, Any]:
    """Return the compact data-quality contract consumed by the admin UI."""

    source_kind = "ORIGINAL"
    source_path = demo_path if demo_path.exists() else canonical_path
    frame, report = _read_validated(source_path)

    rain = frame[[f"precip_{station}" for station in STATIONS]]
    wet = rain.max(axis=1) > 0
    all_same = rain.nunique(axis=1, dropna=False) == 1
    suspicious = wet & all_same
    spatially_distinct_wet = wet & ~all_same

    recommended = None
    candidates = frame.loc[spatially_distinct_wet, ["datetime"]].copy()
    if not candidates.empty:
        recommended = candidates["datetime"].max().date().isoformat()
    elif wet.any():
        recommended = frame.loc[wet, "datetime"].max().date().isoformat()

    wet_count = int(wet.sum())
    suspicious_count = int(suspicious.sum())
    all_same_count = int(all_same.sum())

    def counts(column: str) -> dict[str, int]:
        if column not in frame:
            return {}
        values = frame[column].fillna("MISSING").astype(str).value_counts()
        return {str(key): int(value) for key, value in values.items()}

    warnings = [
        "SCS-CN là mô hình mưa-dòng chảy phục vụ sandbox, chưa được hiệu chỉnh bằng lưu lượng quan trắc tại trạm.",
        "Cao độ ngập là stage proxy chưa hiệu chỉnh, không phải rating curve và không dùng để phát cảnh báo thật.",
        "Mọi kịch bản chỉ sửa flood_full_history_demo.csv; dữ liệu lịch sử chuẩn không bị ghi đè.",
    ]
    if any(column.startswith("observed_event_") and frame[column].isna().all() for column in frame):
        warnings.append("Một số trường mưa sự kiện quan trắc còn trống; chúng được giữ là thiếu thay vì nội suy giả.")

    return {
        "sourceKind": source_kind,
        "sourcePath": str(source_path),
        "rowCount": int(len(frame)),
        "firstDate": report["dateStart"],
        "lastDate": report["dateEnd"],
        "recommendedDemoDate": recommended,
        "allStationsSameCount": all_same_count,
        "allStationsSamePercent": round(100.0 * all_same_count / len(frame), 4),
        "wetDayCount": wet_count,
        "suspiciousWetDuplicateCount": suspicious_count,
        "suspiciousWetDuplicatePercent": round(
            100.0 * suspicious_count / wet_count, 4
        ) if wet_count else 0.0,
        "missingDateCount": int(report["calendarGaps"]),
        "duplicateDateCount": int(report["remainingDuplicateDates"]),
        "suitableForStationSpatialAnalysis": wet_count > 0 and suspicious_count < wet_count,
        "suitableForDemoBaseline": report["status"] == "PASS" and recommended is not None,
        "rainDataSourceCounts": counts("rain_data_source"),
        "recoveryStatusCounts": counts("rain_recovery_status"),
        "warnings": warnings,
    }


def scs_curve_number_runoff(rainfall_mm: float, curve_number: float) -> float:
    """Compute SCS-CN direct runoff depth in millimetres (Ia = 0.2S)."""

    rainfall = max(0.0, float(rainfall_mm))
    cn = float(np.clip(curve_number, 1.0, 99.0))
    retention = 25400.0 / cn - 254.0
    initial_abstraction = 0.2 * retention
    if rainfall <= initial_abstraction:
        return 0.0
    return (rainfall - initial_abstraction) ** 2 / (
        rainfall + 0.8 * retention
    )


def _number(payload: Mapping[str, Any], key: str, default: float) -> float:
    value = payload.get(key, default)
    if value is None:
        value = default
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise DemoScenarioError(f"{key} phải là số") from exc
    if not np.isfinite(number):
        raise DemoScenarioError(f"{key} phải là số hữu hạn")
    return number


def _rain_by_station(payload: Mapping[str, Any]) -> dict[str, float]:
    uniform = payload.get("uniformRainMm")
    if uniform is not None:
        rain = _number(payload, "uniformRainMm", 0.0)
        values = {station: rain for station in STATIONS}
    else:
        provided = [payload.get(field) for field in STATION_REQUEST_FIELDS.values()]
        if all(value is None for value in provided):
            raise DemoScenarioError("Hãy nhập mưa toàn huyện hoặc ít nhất một trạm")
        values = {
            station: _number(payload, field, 0.0)
            for station, field in STATION_REQUEST_FIELDS.items()
        }
    if any(value < 0 or value > 500 for value in values.values()):
        raise DemoScenarioError("Lượng mưa mỗi trạm phải nằm trong khoảng 0-500 mm")
    return values


def _risk_level(effective_rainfall_mm: float) -> str:
    if effective_rainfall_mm >= 80:
        return "DANGER"
    if effective_rainfall_mm >= 50:
        return "WARNING"
    if effective_rainfall_mm >= 20:
        return "WATCH"
    return "NORMAL"


def run_demo_scenario(
    payload: Mapping[str, Any],
    canonical_path: Path = CANONICAL_HISTORY,
    demo_path: Path = DEMO_HISTORY,
) -> dict[str, Any]:
    """Evaluate one deterministic scenario and store only its sandbox row."""

    scenario_name = str(payload.get("scenarioName") or "").strip()
    if not scenario_name:
        raise DemoScenarioError("Tên kịch bản không được để trống")
    rain_by_station = _rain_by_station(payload)
    soil_pct = _number(payload, "soilSaturationPct", 70.0)
    duration_hours = _number(payload, "durationHours", 6.0)
    manual_rise = _number(payload, "manualWaterRiseM", 0.0)
    if not 0 <= soil_pct <= 100:
        raise DemoScenarioError("Độ bão hòa đất phải nằm trong khoảng 0-100%")
    if not 1 <= duration_hours <= 168:
        raise DemoScenarioError("Thời gian mưa phải nằm trong khoảng 1-168 giờ")
    if not -5 <= manual_rise <= 10:
        raise DemoScenarioError("Điều chỉnh cao độ nước phải nằm trong khoảng -5 đến 10 m")

    with _DEMO_LOCK:
        canonical, _ = _read_validated(canonical_path)
        canonical_hash = sha256(canonical_path)
        baseline_raw = payload.get("baselineDate")
        try:
            baseline_date = (
                pd.Timestamp(baseline_raw).normalize()
                if baseline_raw
                else canonical["datetime"].max()
            )
        except (TypeError, ValueError) as exc:
            raise DemoScenarioError("baselineDate phải có định dạng YYYY-MM-DD") from exc
        matches = canonical.index[canonical["datetime"] == baseline_date]
        if len(matches) != 1:
            raise DemoScenarioError(
                f"Ngày nền {baseline_date.date().isoformat()} không có trong lịch sử chuẩn"
            )
        baseline_index = int(matches[0])
        baseline = canonical.loc[baseline_index]

        basin_rainfall = sum(
            rain_by_station[station] * STATION_WEIGHTS[station]
            for station in STATIONS
        )
        base_cn = float(baseline.get("adjusted_curve_number", 85.0))
        if not np.isfinite(base_cn):
            base_cn = 85.0
        adjusted_cn = float(np.clip(base_cn + (soil_pct - 50.0) * 0.12, 45.0, 98.0))
        effective_rainfall = scs_curve_number_runoff(basin_rainfall, adjusted_cn)
        runoff_coefficient = (
            effective_rainfall / basin_rainfall if basin_rainfall > 0 else 0.0
        )

        catchment_area = float(baseline.get("catchment_area_km2", 188.705945))
        if not np.isfinite(catchment_area) or catchment_area <= 0:
            catchment_area = 188.705945
        runoff_volume = effective_rainfall * catchment_area * 1000.0
        hydrograph_base_hours = max(6.0, duration_hours * 3.0 + 6.0)
        peak_discharge = 2.0 * runoff_volume / (hydrograph_base_hours * 3600.0)
        peak_hour = min(duration_hours, duration_hours * 0.6 + 1.5)

        # This deliberately mirrors the project's legacy 78 m + index/10 demo
        # bridge.  It is not a physical rating curve and is never used for ML.
        stage_from_runoff = BASE_STAGE_M + min(10.0, effective_rainfall / 10.0)
        simulated_stage = float(np.clip(stage_from_runoff + manual_rise, 73.0, 98.0))

        demo = canonical.copy()
        for station, rainfall in rain_by_station.items():
            demo.loc[baseline_index, f"precip_{station}"] = rainfall
            demo.loc[baseline_index, f"soil_{station}"] = soil_pct / 100.0
            demo.loc[baseline_index, f"soil_fatigue_{station}"] = soil_pct / 100.0

        updates: dict[str, Any] = {
            "runoff_coefficient": runoff_coefficient,
            "adjusted_curve_number": adjusted_cn,
            "effective_rainfall_mm": effective_rainfall,
            "runoff_volume_m3": runoff_volume,
            "runoff_mean_discharge_m3s": runoff_volume / (duration_hours * 3600.0),
            "direct_runoff_peak_m3s": peak_discharge,
            "hydrologic_discharge_proxy_peak_m3s": peak_discharge,
            "water_index_legacy": effective_rainfall,
            "hydrology_method": "SCS_CN_V1_DEMO_ONLY",
            "stage_proxy_method": STAGE_SOURCE,
            "stage_response_proxy_max_0_1": min(1.0, effective_rainfall / 100.0),
            "stage_response_proxy_end_0_1": min(1.0, effective_rainfall / 100.0),
            "stage_response_proxy_mean_0_1": min(1.0, effective_rainfall / 200.0),
            "stage_proxy_peak_hour_local": peak_hour,
            "stage_proxy_training_weight": 0.0,
            "stage_proxy_evaluation_eligible": "NO_DEMO_ONLY",
            "rain_data_source": "DEMO_USER_INPUT",
            "rain_recovery_status": "DEMO_ONLY",
            "rain_quality_flag": "DEMO_ONLY_NOT_FOR_TRAINING",
            "rain_training_eligible": False,
            "rain_training_weight": 0.0,
        }
        for column, value in updates.items():
            if column in demo.columns:
                if column == "rain_training_eligible":
                    value = (
                        False
                        if pd.api.types.is_bool_dtype(demo[column].dtype)
                        else 0.0
                    )
                demo.loc[baseline_index, column] = value

        normalized, report = normalize_history(
            demo, expected_columns=canonical.columns.tolist()
        )
        _write_atomic(normalized, demo_path)
        if sha256(canonical_path) != canonical_hash:
            raise RuntimeError("Dữ liệu lịch sử chuẩn đã thay đổi ngoài ý muốn")

    return {
        "scenarioId": str(uuid4()),
        "scenarioName": scenario_name,
        "baselineDate": baseline_date.date().isoformat(),
        "rainByStation": {key: round(value, 4) for key, value in rain_by_station.items()},
        "durationHours": round(duration_hours, 4),
        "rainIntensityMmPerHour": round(basin_rainfall / duration_hours, 4),
        "soilSaturationPct": round(soil_pct, 4),
        "hydrologyEngine": HYDROLOGY_ENGINE,
        "stageSource": STAGE_SOURCE,
        "adjustedCurveNumber": round(adjusted_cn, 4),
        "effectiveRainfallMm": round(effective_rainfall, 4),
        "peakDischargeM3s": round(peak_discharge, 4),
        "peakHour": round(peak_hour, 4),
        "basinPrecipMm": round(basin_rainfall, 4),
        "waterIndex": round(effective_rainfall, 4),
        "simulatedFloodLevel": round(simulated_stage, 4),
        "manualWaterRiseM": round(manual_rise, 4),
        "riskLevel": _risk_level(effective_rainfall),
        "historyRows": int(len(normalized)),
        "historyValidation": report["status"],
        "sandboxPath": str(demo_path),
        "trainingEligible": False,
        "simulationNote": str(payload.get("simulationNote") or "").strip(),
        "disclaimer": "Stage proxy chưa hiệu chỉnh; chỉ dùng để kích hoạt lớp tác động PostGIS trong demo.",
    }
