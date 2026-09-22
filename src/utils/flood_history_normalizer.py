"""Deterministic validation and normalization for the canonical flood history.

The normalizer is deliberately fail-closed: identical duplicate dates can be
collapsed, but two different records for the same date are never guessed or
silently overwritten.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd


STATIONS = ("Y_TY", "SANG_MA_SAO", "TRINH_TUONG", "BAT_XAT")
STATION_WEIGHTS = {
    "Y_TY": 0.4,
    "SANG_MA_SAO": 0.2,
    "TRINH_TUONG": 0.2,
    "BAT_XAT": 0.2,
}

# These fields are provenance/categories. Every other canonical field must be
# numeric, so a malformed value cannot silently turn a whole column into text.
TEXT_COLUMNS = {
    "rain_data_source",
    "rain_recovery_status",
    "rain_quality_flag",
    "hydrology_method",
    "water_index_legacy_method",
    "verified_event_id",
    "event_label_source_url",
    "event_label_status",
    "gauge_correction_id",
    "gauge_correction_source_url",
    "gauge_correction_method",
    "rain_harmonization_version",
    "rain_harmonization_method",
    "glofas_hydrology_source",
    "glofas_feature_date_rule",
    "archived_forecast_complete",
    "archived_forecast_source",
    "archived_forecast_issue_rule",
    "hourly_proxy_complete",
    "stage_proxy_peak_time_local",
    "stage_proxy_method",
    "stage_proxy_observation_class",
    "stage_proxy_evaluation_eligible",
    "observed_event_precip_available",
    "observed_event_provenance_json",
    "observed_event_usage",
    "observed_event_period_Y_TY",
    "observed_event_source_url_Y_TY",
    "observed_event_period_SANG_MA_SAO",
    "observed_event_source_url_SANG_MA_SAO",
    "observed_event_period_TRINH_TUONG",
    "observed_event_source_url_TRINH_TUONG",
    "observed_event_period_BAT_XAT",
    "observed_event_source_url_BAT_XAT",
    "archived_forecast_d1_d2_complete",
    "archived_forecast_d3_complete",
    "rain_consensus_sources_Y_TY",
    "rain_selection_method_Y_TY",
    "rain_consensus_sources_SANG_MA_SAO",
    "rain_selection_method_SANG_MA_SAO",
    "rain_consensus_sources_TRINH_TUONG",
    "rain_selection_method_TRINH_TUONG",
    "rain_consensus_sources_BAT_XAT",
    "rain_selection_method_BAT_XAT",
}

SENTINELS = (-999.0, -9999.0, 9999.0)


class FloodHistoryValidationError(ValueError):
    """Raised when canonical history cannot be normalized without guessing."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _required_columns() -> list[str]:
    columns = ["datetime", "runoff_coefficient", "impact_score", "is_event"]
    for station in STATIONS:
        columns.extend(
            [
                f"precip_{station}",
                f"soil_{station}",
                f"soil_fatigue_{station}",
            ]
        )
    return columns


def _nonempty_mask(series: pd.Series) -> pd.Series:
    if pd.api.types.is_string_dtype(series.dtype) or series.dtype == object:
        return series.notna() & series.astype("string").str.strip().ne("")
    return series.notna()


def _corrected_count(actual: pd.Series | None, expected: pd.Series) -> int:
    if actual is None:
        return int(expected.notna().sum())
    actual_numeric = pd.to_numeric(actual, errors="coerce")
    return int(
        (~np.isclose(actual_numeric, expected, rtol=1e-9, atol=1e-9, equal_nan=True)).sum()
    )


def normalize_history(
    source: pd.DataFrame,
    *,
    expected_columns: Iterable[str] | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Return a canonical frame and an audit report.

    Missing optional provider data remains missing. Only deterministic derived
    fields are recalculated. Conflicting duplicate dates and calendar gaps are
    rejected instead of being filled with invented observations.
    """

    frame = source.copy()
    original_rows = len(frame)
    duplicate_columns = frame.columns[frame.columns.duplicated()].tolist()
    if duplicate_columns:
        raise FloodHistoryValidationError(
            f"Duplicate column names: {sorted(set(duplicate_columns))}"
        )

    if expected_columns is not None:
        expected = list(expected_columns)
        missing = [column for column in expected if column not in frame.columns]
        unexpected = [column for column in frame.columns if column not in expected]
        if missing or unexpected:
            raise FloodHistoryValidationError(
                f"Schema changed; missing={missing}, unexpected={unexpected}"
            )

    missing_required = [column for column in _required_columns() if column not in frame]
    if missing_required:
        raise FloodHistoryValidationError(f"Missing required columns: {missing_required}")

    parsed_dates = pd.to_datetime(frame["datetime"], errors="coerce")
    invalid_dates = int(parsed_dates.isna().sum())
    if invalid_dates:
        raise FloodHistoryValidationError(f"Invalid datetime values: {invalid_dates}")
    frame["datetime"] = parsed_dates.dt.normalize()

    sentinel_counts: dict[str, int] = {}
    numeric_columns: list[str] = []
    for column in frame.columns:
        if column == "datetime":
            continue
        if column in TEXT_COLUMNS:
            frame[column] = frame[column].astype("string").str.strip().replace("", pd.NA)
            continue
        raw = frame[column]
        numeric = pd.to_numeric(raw, errors="coerce")
        invalid = _nonempty_mask(raw) & numeric.isna()
        if invalid.any():
            examples = raw.loc[invalid].astype(str).head(3).tolist()
            raise FloodHistoryValidationError(
                f"Non-numeric values in {column}: {examples}"
            )
        sentinel_count = int(numeric.isin(SENTINELS).sum())
        if sentinel_count:
            sentinel_counts[column] = sentinel_count
            numeric = numeric.mask(numeric.isin(SENTINELS))
        frame[column] = numeric
        numeric_columns.append(column)

    duplicate_mask = frame["datetime"].duplicated(keep=False)
    identical_duplicates_removed = 0
    if duplicate_mask.any():
        conflicts: list[dict[str, Any]] = []
        for date_value, group in frame.loc[duplicate_mask].groupby("datetime", sort=True):
            conflict_columns = [
                column
                for column in frame.columns
                if column != "datetime" and group[column].nunique(dropna=False) > 1
            ]
            if conflict_columns:
                conflicts.append(
                    {
                        "date": date_value.date().isoformat(),
                        "columns": conflict_columns[:12],
                    }
                )
            else:
                identical_duplicates_removed += len(group) - 1
        if conflicts:
            raise FloodHistoryValidationError(
                "Conflicting duplicate dates; manual resolution required: "
                + json.dumps(conflicts[:10], ensure_ascii=False)
            )
        frame = frame.drop_duplicates(subset="datetime", keep="first")

    frame = frame.sort_values("datetime", kind="stable").reset_index(drop=True)
    if frame.empty:
        raise FloodHistoryValidationError("Flood history is empty")

    expected_dates = pd.date_range(frame["datetime"].min(), frame["datetime"].max(), freq="D")
    missing_dates = expected_dates.difference(frame["datetime"])
    if len(missing_dates):
        preview = [value.date().isoformat() for value in missing_dates[:10]]
        raise FloodHistoryValidationError(
            f"Calendar gaps ({len(missing_dates)}): {preview}"
        )

    # Labels can legitimately lag behind observations. Keep them missing rather
    # than turning an unevaluated day into a false zero/non-event.
    required_values = [
        column
        for column in _required_columns()
        if column not in {"datetime", "impact_score", "is_event"}
    ]
    missing_values = {
        column: int(frame[column].isna().sum())
        for column in required_values
        if frame[column].isna().any()
    }
    if missing_values:
        raise FloodHistoryValidationError(
            f"Missing required values: {missing_values}"
        )

    finite_failures = {
        column: int((~np.isfinite(frame[column].dropna())).sum())
        for column in numeric_columns
        if (~np.isfinite(frame[column].dropna())).any()
    }
    if finite_failures:
        raise FloodHistoryValidationError(f"Non-finite numeric values: {finite_failures}")

    nonnegative_columns = ["runoff_coefficient", "impact_score"]
    for station in STATIONS:
        nonnegative_columns.extend(
            [
                f"precip_{station}",
                f"soil_{station}",
                f"soil_fatigue_{station}",
            ]
        )
    negative = {
        column: int((frame[column] < 0).sum())
        for column in nonnegative_columns
        if (frame[column] < 0).any()
    }
    if negative:
        raise FloodHistoryValidationError(f"Negative physical values: {negative}")

    bounded = ["runoff_coefficient", "is_event"]
    bounded.extend(f"soil_{station}" for station in STATIONS)
    bounded.extend(f"soil_fatigue_{station}" for station in STATIONS)
    out_of_range = {
        column: int(((frame[column] < 0) | (frame[column] > 1)).sum())
        for column in bounded
        if ((frame[column] < 0) | (frame[column] > 1)).any()
    }
    if out_of_range:
        raise FloodHistoryValidationError(f"Values outside [0, 1]: {out_of_range}")

    formula_corrections: dict[str, int] = {}
    for station in STATIONS:
        precipitation = frame[f"precip_{station}"]
        rolling_3d = precipitation.rolling(3, min_periods=1).sum()
        rolling_5d = precipitation.rolling(5, min_periods=1).sum()
        interaction = rolling_3d * frame[f"soil_{station}"]
        for column, expected_values in (
            (f"precip_3d_{station}", rolling_3d),
            (f"precip_5d_{station}", rolling_5d),
            (f"interaction_risk_{station}", interaction),
        ):
            formula_corrections[column] = _corrected_count(frame.get(column), expected_values)
            frame[column] = expected_values

    basin_rainfall = sum(
        frame[f"precip_{station}"] * weight
        for station, weight in STATION_WEIGHTS.items()
    )
    derived = {
        "basin_rainfall_mm": basin_rainfall,
        "basin_precip": basin_rainfall * frame["runoff_coefficient"],
        "day_of_year": frame["datetime"].dt.dayofyear.astype(float),
    }
    derived["sin_season"] = np.sin(2 * np.pi * derived["day_of_year"] / 365.25)
    derived["cos_season"] = np.cos(2 * np.pi * derived["day_of_year"] / 365.25)
    for column, expected_values in derived.items():
        formula_corrections[column] = _corrected_count(frame.get(column), expected_values)
        frame[column] = expected_values

    if expected_columns is not None:
        frame = frame[list(expected_columns)]

    remaining_duplicate_dates = int(frame["datetime"].duplicated().sum())
    remaining_duplicate_rows = int(frame.duplicated().sum())
    if remaining_duplicate_dates or remaining_duplicate_rows:
        raise FloodHistoryValidationError(
            "Duplicates remain after normalization: "
            f"dates={remaining_duplicate_dates}, rows={remaining_duplicate_rows}"
        )

    all_null_columns = [column for column in frame if frame[column].isna().all()]
    report: dict[str, Any] = {
        "status": "PASS",
        "rowsBefore": int(original_rows),
        "rowsAfter": int(len(frame)),
        "columns": int(len(frame.columns)),
        "dateStart": frame["datetime"].min().date().isoformat(),
        "dateEnd": frame["datetime"].max().date().isoformat(),
        "identicalDuplicateDatesRemoved": int(identical_duplicates_removed),
        "conflictingDuplicateDates": 0,
        "remainingDuplicateDates": remaining_duplicate_dates,
        "remainingDuplicateRows": remaining_duplicate_rows,
        "calendarGaps": 0,
        "invalidDates": 0,
        "sentinelsConvertedToMissing": sentinel_counts,
        "formulaCorrections": {
            key: value for key, value in formula_corrections.items() if value
        },
        "allNullOptionalColumns": all_null_columns,
        "note": (
            "Equal values between stations are retained. They can be legitimate "
            "coarse-grid source aliasing and are not duplicate records."
        ),
    }
    return frame, report


def normalize_csv(
    path: Path,
    *,
    write: bool = False,
    report_path: Path | None = None,
) -> dict[str, Any]:
    """Validate a CSV and optionally replace it atomically with normalized data."""

    path = path.resolve()
    before_sha = sha256(path)
    source = pd.read_csv(path, low_memory=False, float_precision="round_trip")
    expected_columns = source.columns.tolist()
    normalized, report = normalize_history(source, expected_columns=expected_columns)

    report.update(
        {
            "path": str(path),
            "writeRequested": bool(write),
            "sha256Before": before_sha,
        }
    )
    changed = False
    if write:
        temporary = path.with_suffix(path.suffix + ".normalizing")
        normalized.to_csv(
            temporary,
            index=False,
            date_format="%Y-%m-%d",
            # 17 significant digits round-trip IEEE-754 values, making a
            # second normalization byte-for-byte stable.
            float_format="%.17g",
            lineterminator="\n",
        )
        after_candidate_sha = sha256(temporary)
        changed = after_candidate_sha != before_sha
        if changed:
            os.replace(temporary, path)
        else:
            temporary.unlink()
    report["fileChanged"] = changed
    report["sha256After"] = sha256(path)

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        temporary_report = report_path.with_suffix(report_path.suffix + ".tmp")
        temporary_report.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        os.replace(temporary_report, report_path)
    return report
