# SIH26162 Project Guide (for presentation)

**One line:** NASA satellites report heat spots; this system tells an analyst which ones look like
persistent or industrial heat sources and which look like short-lived vegetation fires.

## 1. Data flow, left to right

```
NASA FIRMS (VIIRS)  ->  grid cells (0.01 deg)  ->  features  ->  XGBoost model  ->  FastAPI  ->  React map
        data/raw          data/processed          ml/train_model     ml/saved        backend       frontend
                                   OpenStreetMap context  ----------------------->  shown as evidence only
```

## 2. Folder by folder

| Folder | Role | Key files |
|---|---|---|
| `data/` | Raw FIRMS archive, processed grid features, OSM context | `processed/firms_spatial_features.csv` |
| `ml/` | Train and use the classifier | `train_model.py`, `predictor.py`, `saved/` |
| `backend/` | REST API, database access, live data ingest | `main.py`, `queries.py`, `fetch_live_data.py` |
| `database/` | PostgreSQL + PostGIS table | `schema.sql` |
| `frontend/` | Dashboard | `src/` |
| `tests/` | Checks for predictor, API, database | `test_*.py` |
| `docs/` | Plans, validation, contracts | `ML_PLAN.md`, `ml_validation.md` |

## 3. The model in short
- Input: 10 FIRMS features per grid cell (counts, day/night counts, FRP, brightness, confidence).
- Output: one of 4 classes: vegetation/agricultural, industrial candidate, persistent thermal source, other/ephemeral.
- Split by 0.10 degree spatial blocks so neighbouring cells never sit in both train and test.
- Result: macro F1 about 0.82 on the held-out blocks.

## 4. API endpoints (backend/main.py)
`/api/health`, `/api/hotspots`, `/api/hotspots/stats`, `/api/hotspots/nearby`,
`/api/hotspots/{id}`, `/api/hotspots/{id}/classify`, `POST /api/hotspots/classify`, `POST /api/predict`,
`/api/models/summary`.

## 5. Honest limitations (say these before they are asked)
- Labels come from a rule on FIRMS behaviour, not from verified ground truth, so scores show agreement with that rule.
- OSM did not improve the model in controlled tests, so it is shown as supporting evidence only.
- OSM context covers only part of the grid; unqueried cells are treated as unknown.
- Next step: validate against a list of known industrial sites.
