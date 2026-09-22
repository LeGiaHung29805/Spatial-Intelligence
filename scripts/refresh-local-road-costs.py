"""Refresh local-only road costs from the latest canonical flood history.

This command intentionally does not update PostgreSQL or activate a model.
It preserves a rollback graph and stamps the local graph with provenance.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

import joblib
import networkx as nx
import numpy as np
import osmnx as ox
import pandas as pd
from keras.models import load_model
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.module2_prediction.prediction_features import (  # noqa: E402
    build_flood_sequence,
    positive_class_probabilities,
    prepare_landslide_features,
)


LEGACY_COLUMNS = [
    "datetime", "precip_Y_TY", "soil_Y_TY", "precip_SANG_MA_SAO",
    "soil_SANG_MA_SAO", "precip_TRINH_TUONG", "soil_TRINH_TUONG",
    "precip_BAT_XAT", "soil_BAT_XAT", "soil_fatigue_Y_TY",
    "soil_fatigue_SANG_MA_SAO", "soil_fatigue_TRINH_TUONG",
    "soil_fatigue_BAT_XAT", "basin_precip", "water_level", "impact_score",
    "is_event", "elevation", "slope", "landcover", "precip_3d_Y_TY",
    "precip_5d_Y_TY", "interaction_risk_Y_TY", "precip_3d_SANG_MA_SAO",
    "precip_5d_SANG_MA_SAO", "interaction_risk_SANG_MA_SAO",
    "precip_3d_TRINH_TUONG", "precip_5d_TRINH_TUONG",
    "interaction_risk_TRINH_TUONG", "precip_3d_BAT_XAT",
    "precip_5d_BAT_XAT", "interaction_risk_BAT_XAT", "day_of_year",
    "sin_season", "cos_season",
]

DEFAULT_WEIGHTS = {
    "safety": {
        "w_distance": 0.02832, "w_flood": 0.23087,
        "w_landslide": 0.38047, "w_capacity": 0.08544,
        "w_bridge": 0.13998, "w_report": 0.13493,
    },
    "rescue": {
        "w_distance": 0.09410, "w_flood": 0.05676,
        "w_landslide": 0.26796, "w_capacity": 0.31187,
        "w_bridge": 0.15103, "w_report": 0.11827,
    },
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_csv(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    frame.to_csv(temporary, index=False)
    os.replace(temporary, path)


def load_env(path: Path) -> None:
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'") )


def database_engine(env_file: Path):
    load_env(env_file)
    user = os.getenv("DB_USERNAME", os.getenv("DB_USER", "postgres"))
    password = os.getenv("DB_PASSWORD")
    if not password:
        raise RuntimeError("DB_PASSWORD is required to read buildings and AHP weights")
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "5432")
    database = os.getenv("DB_NAME", "GuardBatXat")
    return create_engine(f"postgresql://{user}:{password}@{host}:{port}/{database}")


def legacy_view(canonical: pd.DataFrame) -> pd.DataFrame:
    frame = canonical.copy()
    frame["datetime"] = pd.to_datetime(frame["datetime"], errors="raise")
    frame = frame.sort_values("datetime").drop_duplicates("datetime", keep="last")
    stations = ("Y_TY", "SANG_MA_SAO", "TRINH_TUONG", "BAT_XAT")
    for station in stations:
        precipitation = f"precip_{station}"
        soil = f"soil_{station}"
        fatigue = f"soil_fatigue_{station}"
        frame[precipitation] = pd.to_numeric(frame[precipitation], errors="coerce").fillna(0.0)
        frame[soil] = pd.to_numeric(frame[soil], errors="coerce").ffill().fillna(0.5)
        frame[fatigue] = pd.to_numeric(frame[fatigue], errors="coerce").fillna(0.0)
        frame[f"precip_3d_{station}"] = frame[precipitation].rolling(3, min_periods=1).sum()
        frame[f"precip_5d_{station}"] = frame[precipitation].rolling(5, min_periods=1).sum()
        frame[f"interaction_risk_{station}"] = frame[f"precip_3d_{station}"] * frame[soil]
    frame["basin_precip"] = (
        frame["precip_Y_TY"] * 0.4 + frame["precip_SANG_MA_SAO"] * 0.2
        + frame["precip_TRINH_TUONG"] * 0.2 + frame["precip_BAT_XAT"] * 0.2
    )
    levels = []
    previous = 0.0
    for value in frame["basin_precip"].to_numpy(dtype=float):
        previous = float(value) + 0.85 * previous
        levels.append(previous)
    frame["water_level"] = levels
    frame["day_of_year"] = frame["datetime"].dt.dayofyear
    frame["sin_season"] = np.sin(2 * np.pi * frame["day_of_year"] / 365.25)
    frame["cos_season"] = np.cos(2 * np.pi * frame["day_of_year"] / 365.25)
    for column in ("impact_score", "is_event", "elevation", "slope", "landcover"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce").ffill().fillna(0.0)
    return frame[LEGACY_COLUMNS]


def get_weights(connection) -> tuple[dict, dict, dict]:
    rows = connection.execute(text(
        "SELECT strategy_name, w_distance, w_flood, w_landslide, "
        "w_capacity, w_bridge, w_report FROM batxat_ahp_weights"
    )).mappings()
    found = {str(row["strategy_name"]): {k: float(row[k]) for k in row if k != "strategy_name"} for row in rows}
    safety = found.get("safety", DEFAULT_WEIGHTS["safety"])
    rescue = found.get("rescue", DEFAULT_WEIGHTS["rescue"])
    sources = {"safety": "database" if "safety" in found else "fallback", "rescue": "database" if "rescue" in found else "fallback"}
    return safety, rescue, sources


def calculate_cost(frame: pd.DataFrame, weights: dict, flood: float, landslide: float) -> np.ndarray:
    local_flood = flood * (1000.0 / (frame["avg_elevation"] + 1.0)) * 10000.0
    local_landslide = landslide * (frame["avg_slope"] / 35.0) * 15000.0
    return (
        weights["w_distance"] * frame["length_m"]
        + weights["w_flood"] * local_flood
        + weights["w_landslide"] * local_landslide
        + weights["w_capacity"] * frame["road_capacity"] * 1000.0
        + weights["w_bridge"] * frame["is_bridge"] * 5000.0
        + weights["w_report"] * frame["community_report"] * 20000.0
    ).to_numpy(dtype=float)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--canonical", type=Path, required=True)
    parser.add_argument("--env-file", type=Path, required=True)
    args = parser.parse_args()

    stamp = datetime.now().astimezone()
    run_id = stamp.strftime("road_forecast_refresh_%Y%m%d_%H%M%S")
    result_dir = ROOT / "results" / run_id
    result_dir.mkdir(parents=True)

    canonical = pd.read_csv(args.canonical, low_memory=False)
    dates = pd.to_datetime(canonical["datetime"], errors="raise")
    if dates.duplicated().any() or not dates.is_monotonic_increasing:
        raise ValueError("Canonical dates must be unique and sorted")
    expected = pd.date_range(dates.min(), dates.max(), freq="D")
    if len(expected) != len(dates):
        raise ValueError("Canonical history has internal calendar gaps")

    canonical_output = ROOT / "data" / "processed" / "flood_full_history.csv"
    canonical_output.parent.mkdir(parents=True, exist_ok=True)
    canonical_temporary = canonical_output.with_suffix(canonical_output.suffix + ".tmp")
    shutil.copyfile(args.canonical, canonical_temporary)
    os.replace(canonical_temporary, canonical_output)
    legacy = legacy_view(canonical)
    active_output = ROOT / "data" / "processed" / "flood_training_data_lstm.csv"
    atomic_csv(legacy.tail(750), active_output)

    flood_model_path = ROOT / "models" / "lstm_flood_v1_20260803_2320.keras"
    flood_scaler_path = ROOT / "models" / "scaler_lstm_v1_20260803_2320.pkl"
    landslide_model_path = ROOT / "models" / "rf_dynamic_landslide_model.pkl"
    flood_model = load_model(flood_model_path, compile=False)
    scaler = joblib.load(flood_scaler_path)
    landslide_model = joblib.load(landslide_model_path)
    sequence = build_flood_sequence(canonical, scaler)
    flood_probability = float(np.asarray(flood_model.predict(sequence, verbose=0)).reshape(-1)[0])

    engine = database_engine(args.env_file)
    with engine.connect() as connection:
        buildings = pd.read_sql(text(
            "SELECT id, elevation_z, dist_to_water, slope, landcover "
            "FROM batxat_buildings ORDER BY id"
        ), connection)
        safety, rescue, weight_sources = get_weights(connection)
    latest_weather = legacy.iloc[-1]
    building_features = prepare_landslide_features(buildings, latest_weather)
    landslide_probability = float(positive_class_probabilities(landslide_model, building_features).max())

    graph_path = ROOT / "models" / "baxat_mcdm_final.graphml"
    rollback_path = result_dir / "baxat_mcdm_final.before.graphml"
    shutil.copy2(graph_path, rollback_path)
    original_hash = sha256(graph_path)
    graph = ox.load_graphml(graph_path)
    edges = []
    keys = []
    for u, v, key, data in graph.edges(data=True, keys=True):
        keys.append((u, v, key))
        edges.append(data)
    edge_frame = pd.DataFrame(edges)
    numeric = ("avg_slope", "avg_elevation", "length_m", "road_capacity", "is_bridge", "community_report")
    for column in numeric:
        edge_frame[column] = pd.to_numeric(edge_frame[column], errors="coerce").fillna(0.0)
    safety_cost = calculate_cost(edge_frame, safety, flood_probability, landslide_probability)
    speed_cost = calculate_cost(edge_frame, rescue, flood_probability, landslide_probability)
    nx.set_edge_attributes(graph, dict(zip(keys, safety_cost, strict=True)), "cost_safety")
    nx.set_edge_attributes(graph, dict(zip(keys, speed_cost, strict=True)), "cost_speed")
    graph.graph.update({
        "risk_source_date": str(dates.max().date()),
        "risk_issue_date": str(stamp.date()),
        "risk_model_state": "LEGACY_LOCAL_ONLY_NOT_APPROVED",
        "risk_flood_pct": flood_probability * 100.0,
        "risk_landslide_pct": landslide_probability * 100.0,
        "risk_history_sha256": sha256(args.canonical),
    })
    temporary_graph = graph_path.with_suffix(".rebuild.graphml")
    ox.save_graphml(graph, temporary_graph)
    os.replace(temporary_graph, graph_path)

    result = {
        "status": "PASS_LOCAL_ONLY_ROAD_ASSIGNMENT",
        "sourceDate": str(dates.max().date()),
        "issueDate": str(stamp.date()),
        "historyRows": int(len(canonical)),
        "historyColumns": int(len(canonical.columns)),
        "canonicalSha256": sha256(canonical_output),
        "floodRiskPct": flood_probability * 100.0,
        "landslideRiskPct": landslide_probability * 100.0,
        "buildingCount": int(len(buildings)),
        "edgeCount": int(len(keys)),
        "finiteCostSafety": int(np.isfinite(safety_cost).sum()),
        "finiteCostSpeed": int(np.isfinite(speed_cost).sum()),
        "costSafetyMin": float(safety_cost.min()),
        "costSafetyMax": float(safety_cost.max()),
        "costSpeedMin": float(speed_cost.min()),
        "costSpeedMax": float(speed_cost.max()),
        "weights": {"safety": safety, "rescue": rescue, "sources": weight_sources},
        "graph": str(graph_path),
        "rollbackGraph": str(rollback_path),
        "originalGraphSha256": original_hash,
        "rollbackGraphSha256": sha256(rollback_path),
        "refreshedGraphSha256": sha256(graph_path),
        "modelState": "LEGACY_LOCAL_ONLY_NOT_APPROVED",
        "databaseUnchanged": True,
        "modelArtifacts": {
            str(path.relative_to(ROOT)): sha256(path)
            for path in (flood_model_path, flood_scaler_path, landslide_model_path)
        },
    }
    (result_dir / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    (ROOT / "data" / "processed" / "legacy_data_sync.json").write_text(json.dumps({
        "generatedAt": stamp.isoformat(),
        "sourcePath": str(args.canonical),
        "sourceSha256": sha256(args.canonical),
        "normalizationContract": "CANONICAL_210_COLUMNS_PLUS_LEGACY_750_ROW_CONTEXT",
        "rows": int(len(canonical)), "activeContextRows": int(len(legacy.tail(750))),
        "columns": int(len(canonical.columns)), "dateStart": str(dates.min().date()),
        "dateEnd": str(dates.max().date()), "duplicateDates": int(dates.duplicated().sum()),
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
