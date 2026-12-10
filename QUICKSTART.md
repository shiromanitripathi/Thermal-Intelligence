# Quick Start: Run SIH26162 on Your Own Computer

This guide takes you from a fresh download to a working map dashboard. Allow about 30 minutes, most of it for installs and the first data download.

## What you need first

| Tool | Why | Check |
|---|---|---|
| Python 3.12 or newer | backend and model | `python --version` |
| Node.js 20 or newer | React dashboard | `node --version` |
| PostgreSQL 15+ with the **PostGIS** extension | stores the hotspot cells | `psql --version` |
| A free NASA FIRMS MAP key | downloads live satellite data | https://firms.modaps.eosdis.nasa.gov/api/map_key/ |

PostGIS comes with the PostgreSQL installer on Windows (tick it in "Stack Builder"). The database is required for the map and the hotspot endpoints. Without it, only `/api/health`, `/api/models/summary` and `/api/predict` work (see step 8).

## 1. Get the code

Download the ZIP from GitHub and unzip it, or run:

```bash
git clone https://github.com/shiromanitripathi/Thermal-Intelligence.git
cd Thermal-Intelligence
```

Open a terminal **inside this folder** for every step below.

## 2. Python environment

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

This installs what is needed to run the app. To retrain the model, rebuild the data or run the tests, also run `pip install -r requirements-full.txt`.

## 3. Settings file

Copy the template and fill in two values:

```bash
# Windows:  copy .env.example .env
cp .env.example .env
```

Open `.env` and set:
- `FIRMS_MAP_KEY` to the key NASA emailed you
- `DB_PASSWORD` to your PostgreSQL password

Leave `DB_HOST=localhost`, `DB_PORT=5432`, `DB_NAME=thermal_intelligence` and `DB_USER=postgres` unless yours differ. Never commit `.env`.

## 4. Create the database

```bash
psql -U postgres -c "CREATE DATABASE thermal_intelligence;"
psql -U postgres -d thermal_intelligence -f database/schema.sql
```

The two files in `database/migrations/` are only for databases created from an older schema. A fresh database does not need them.

## 5. Load data

```bash
python -m backend.fetch_live_data
```

This downloads recent NASA VIIRS (NOAA-20 and NOAA-21) detections for India, builds the 0.01-degree grid cells and fills the `thermal_events` table. It needs internet and your FIRMS key, and can take several minutes. It prints `THERMAL_EVENTS_DB_ROWS=...` when done.

Optional: attach the OpenStreetMap context included in `data/processed/osm_context_tiles/`:

```bash
python -m backend.enrich_osm
```

Cells without OSM context stay marked as unknown. The API can also look up OSM on demand when you classify a single cell.

## 6. Start the API

```bash
uvicorn backend.main:app --reload --port 8000
```

Open http://localhost:8000/docs to see and try every endpoint.

## 7. Start the dashboard

In a **second** terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. The dashboard talks to the API at `http://localhost:8000`. To use another address, create `frontend/.env` with `VITE_API_BASE_URL=http://your-address:port`. The API only allows requests from `http://localhost:5173`.

## 8. Quick test without a database

With the API running, open http://localhost:8000/api/health and http://localhost:8000/api/models/summary. To classify one cell, send the ten model features to `POST /api/predict` from the `/docs` page, for example:

```json
{
  "event_id": "demo-1",
  "features": {
    "observation_count": 46,
    "day_observations": 10,
    "night_observations": 36,
    "max_frp": 20.0,
    "std_frp": 3.0,
    "mean_brightness": 340.0,
    "max_brightness": 360.0,
    "mean_bright_t31": 300.0,
    "max_bright_t31": 320.0,
    "mean_confidence_score": 50.0
  }
}
```

These are example numbers, not a real detection. All ten features are required: a missing one returns HTTP 422 on purpose.

## 9. Run the tests

```bash
pytest
```

## Optional: retrain the model

Training needs `data/processed/firms_spatial_features.csv`, which is too large for GitHub and is not included. If you have it:

```bash
python -m ml.train_model
```

This rewrites `ml/saved/final_multiclass_model.joblib` and its metadata file.

## Troubleshooting

| Problem | Fix |
|---|---|
| `psql` not found | Add PostgreSQL's `bin` folder to your PATH, or run it from the SQL Shell |
| `extension "postgis" is not available` | Install PostGIS for your PostgreSQL version |
| Connection refused or password error | Check `DB_*` values in `.env` and that PostgreSQL is running |
| `FIRMS_MAP_KEY is missing` | Fill it in `.env` in the project root |
| Model says `MODEL_NOT_AVAILABLE` | `ml/saved/final_multiclass_model.joblib` is missing |
| Model fails to load | Install the pinned version: `pip install xgboost==3.4.1` |
| Browser shows a CORS error | Open the dashboard at `http://localhost:5173`, not another port |
| Map is empty | Step 5 has not completed, or the API is not running on port 8000 |

## Important notes

- Class labels in this project are heuristic weak labels, not verified ground truth. See `docs/ml_validation.md`.
- The model file is a pickle-type artifact. Only load model files you trust.
- Hotspot cells loaded in step 5 come from live data and carry no weak-label targets. The model classifies them when you open or classify a cell.
