"""
FastAPI backend for SIH26162 Thermal Intelligence.

Exposes all REST endpoints in one place:
  - GET  /api/health
  - GET  /api/hotspots
  - GET  /api/hotspots/stats
  - GET  /api/hotspots/nearby
  - GET  /api/hotspots/{hotspot_id}
  - GET  /api/hotspots/{hotspot_id}/classify
  - POST /api/hotspots/classify
  - POST /api/predict
"""

from __future__ import annotations

import json
import math
import os
from typing import Any

import requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from backend.queries import (
    get_hotspot,
    get_hotspot_stats,
    get_hotspots,
    get_nearby_hotspots,
    update_hotspot_osm_context,
)
from backend.schemas import (
    ClassificationRequest,
    ClassificationResponse,
    Hotspot,
    PredictionRequest,
    PredictionResponse,
)
from ml.predictor import METADATA_PATH, get_predictor, predict


app = FastAPI(
    title="Thermal Intelligence & Early Warning System",
    version="0.1.0",
)

# Allow the local Vite React frontend to call this API during development.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def classify_hotspot_cell(input_params: dict[str, Any]) -> dict[str, Any]:
    """
    Prepare one hotspot's feature dictionary and run the ML predictor.

    Never fabricates missing model features: if a required feature is absent,
    predictor.predict() raises ValueError and the API returns HTTP 422.
    """
    model_predictor = get_predictor()

    payload = dict(input_params)
    nested_features = payload.pop("features", None)

    if isinstance(nested_features, dict):
        features = dict(nested_features)
        for key, value in payload.items():
            if value is not None and key not in features:
                features[key] = value
    else:
        features = {
            key: value
            for key, value in payload.items()
            if value is not None
        }

    latitude = features.get("latitude")
    longitude = features.get("longitude")

    if latitude is not None and longitude is not None:
        grid_size = 0.01
        lat_grid = round(round(float(latitude) / grid_size) * grid_size, 4)
        lon_grid = round(round(float(longitude) / grid_size) * grid_size, 4)
        features.setdefault("lat_grid", lat_grid)
        features.setdefault("lon_grid", lon_grid)
        features.setdefault("grid_id", f"{lat_grid}_{lon_grid}")

    event_id = (
        features.get("event_id")
        or features.get("grid_id")
        or "unidentified-event"
    )

    return model_predictor.predict(
        {
            "event_id": str(event_id),
            "features": features,
        }
    )


@app.get("/api/health")
def health_check():
    """Simple liveness endpoint used by the frontend status indicator."""
    return {"status": "ok"}


@app.get("/api/models/summary")
def model_summary():
    """Return trained model metadata and 5-model benchmark comparison scores."""
    if not METADATA_PATH.exists():
        raise HTTPException(
            status_code=404,
            detail="Model metadata file not found",
        )
    return json.loads(METADATA_PATH.read_text(encoding="utf-8"))


@app.get("/api/hotspots", response_model=list[Hotspot])
def list_hotspots(
    min_active_days: int = Query(default=1, ge=1),
    persistent_only: bool = Query(default=False),
    limit: int = Query(default=1500, ge=1, le=10000),
):
    """Fetch thermal event grid cells from PostgreSQL with optional filters."""
    return get_hotspots(
        min_active_days=min_active_days,
        persistent_only=persistent_only,
        limit=limit,
    )


@app.get("/api/hotspots/stats")
def hotspot_summary_stats():
    """Return aggregate counts (total cells, persistent/ephemeral, OSM coverage)."""
    return get_hotspot_stats()


@app.get("/api/hotspots/nearby")
def nearby_hotspots(
    latitude: float = Query(ge=-90, le=90),
    longitude: float = Query(ge=-180, le=180),
    radius_meters: float = Query(default=2000, gt=0, le=100000),
):
    """Find hotspots within radius_meters of (latitude, longitude) using PostGIS."""
    return get_nearby_hotspots(
        latitude,
        longitude,
        radius_meters,
    )


@app.post("/api/hotspots/classify", response_model=ClassificationResponse)
def classify_thermal_source(request: ClassificationRequest):
    """Classify a hotspot from explicit feature values sent in the request body."""
    try:
        return classify_hotspot_cell(
            request.model_dump(exclude_none=True)
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc


def _haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in meters between two WGS84 coordinates."""
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def fetch_live_osm_context(latitude: float, longitude: float, radius_m: int = 2000) -> dict[str, Any] | None:
    """Query OpenStreetMap Overpass API on-demand for industrial/power features within radius_m."""
    delta = radius_m / 111000.0
    s, w, n, e = latitude - delta, longitude - delta, latitude + delta, longitude + delta
    query = (
        f"[out:json][timeout:4];("
        f'nwr["landuse"="industrial"]({s},{w},{n},{e});'
        f'nwr["industrial"]({s},{w},{n},{e});'
        f'nwr["power"]({s},{w},{n},{e});'
        f'nwr["man_made"]({s},{w},{n},{e});'
        f");out center qt;"
    )
    endpoints = [
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    ]
    headers = {"User-Agent": "SIH26162-Thermal-Intelligence/1.0"}

    data = None
    for url in endpoints:
        try:
            resp = requests.post(url, data={"data": query}, headers=headers, timeout=5)
            if resp.ok:
                data = resp.json()
                break
        except Exception:
            continue

    if data is None:
        return None

    elements = data.get("elements", [])
    industrial_count = 0
    power_count = 0
    manmade_count = 0
    min_dist: float | None = None

    for el in elements:
        tags = el.get("tags", {}) or {}
        if tags.get("landuse") == "industrial" or "industrial" in tags or tags.get("building") in {"industrial", "warehouse"}:
            industrial_count += 1
        if "power" in tags:
            power_count += 1
        if "man_made" in tags:
            manmade_count += 1

        center = el.get("center") or el
        el_lat, el_lon = center.get("lat"), center.get("lon")
        if el_lat is not None and el_lon is not None:
            dist = _haversine_m(latitude, longitude, float(el_lat), float(el_lon))
            if min_dist is None or dist < min_dist:
                min_dist = round(dist, 2)

    return {
        "osm_context_available": True,
        "osm_feature_count": len(elements),
        "osm_industrial_count": industrial_count,
        "osm_power_count": power_count,
        "osm_manmade_count": manmade_count,
        "osm_min_distance_m": min_dist,
    }


@app.get(
    "/{hotspot_id}/classify",
    include_in_schema=False,
)
@app.get(
    "/api/hotspots/{hotspot_id}/classify",
    response_model=ClassificationResponse,
)
def classify_by_hotspot_id(hotspot_id: str):
    """Look up a hotspot in PostgreSQL, fetch OSM on demand if missing, and classify it."""
    hotspot = get_hotspot(hotspot_id)

    if hotspot is None:
        raise HTTPException(
            status_code=404,
            detail="Hotspot not found",
        )

    # Fetch and cache real OSM context on-demand if not yet queried for this cell
    if hotspot.get("osm_context_available") is not True:
        lat = hotspot.get("latitude")
        lon = hotspot.get("longitude")
        if lat is not None and lon is not None:
            osm_data = fetch_live_osm_context(float(lat), float(lon))
            if osm_data is not None:
                hotspot = {**hotspot, **osm_data}
                try:
                    update_hotspot_osm_context(hotspot_id, osm_data)
                except Exception:
                    pass

    try:
        return classify_hotspot_cell(hotspot)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc


@app.get("/api/hotspots/{hotspot_id}", response_model=Hotspot)
def hotspot_detail(hotspot_id: str):
    """Return full details for a single hotspot by numeric ID, event_id, or grid_id."""
    hotspot = get_hotspot(hotspot_id)

    if hotspot is None:
        raise HTTPException(
            status_code=404,
            detail="Hotspot not found",
        )

    return hotspot


@app.post("/api/predict", response_model=PredictionResponse)
def predict_event(payload: PredictionRequest) -> PredictionResponse:
    """Validate input features and run the loaded XGBoost model."""
    try:
        result = predict(
            {
                "event_id": payload.event_id,
                "features": payload.features,
            }
        )
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Prediction service failed",
        ) from exc

    return PredictionResponse(**result)
