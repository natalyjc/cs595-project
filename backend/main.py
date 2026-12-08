import csv
import json
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


app = FastAPI(title="ClimateRisk AI API")

ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = ROOT / "backend" / "dist"
RESULTS_DIR = ROOT / "modeling" / "results"
FORECASTS_FILE = RESULTS_DIR / "forecasts.json"
SUMMARY_FILE = RESULTS_DIR / "multi_horizon_summary.csv"
RESULTS_FILE = RESULTS_DIR / "multi_horizon_results.csv"
RAW_DATA_FILE = ROOT / "data" / "raw_emissions.csv"

MODEL_NAME = "blend"  # 50/50 average of ridge and the long-run trend


@lru_cache(maxsize=1)
def load_regions():
    """Original region per country. The model merges small regions into "Other",
    which is fine for training but not what the app should display."""
    if not RAW_DATA_FILE.is_file():
        return {}
    with RAW_DATA_FILE.open(newline="") as f:
        return {r["country"]: r["region"] for r in csv.DictReader(f)}


@lru_cache(maxsize=1)
def load_forecasts():
    if not FORECASTS_FILE.is_file():
        return None
    data = json.loads(FORECASTS_FILE.read_text())
    regions = load_regions()
    for name, info in data["countries"].items():
        info["region"] = regions.get(name, info["region"])
    return data


@lru_cache(maxsize=1)
def load_metrics():
    """Test-set accuracy and interval coverage of the final model, per horizon."""
    if not (SUMMARY_FILE.is_file() and RESULTS_FILE.is_file()):
        return []
    with SUMMARY_FILE.open(newline="") as f:
        coverage = {int(r["horizon"]): float(r["test_coverage"]) for r in csv.DictReader(f)}
    metrics = []
    with RESULTS_FILE.open(newline="") as f:
        for r in csv.DictReader(f):
            if r["model"] != MODEL_NAME:
                continue
            h = int(r["horizon"])
            metrics.append({
                "horizon": h,
                "test_mape_pct": round(float(r["test_mape_pct"]), 2),
                "test_mae_mt": round(float(r["test_mae_mt"]), 1),
                "test_coverage_pct": round(100 * coverage.get(h, float("nan")), 1),
                "n_train": int(r["n_train"]),
                "n_test": int(r["n_test"]),
            })
    return sorted(metrics, key=lambda m: m["horizon"])


@app.get("/health")
def health():
    return {"status": "ok", "model_ready": load_forecasts() is not None}


@app.get("/model-status")
def model_status():
    data = load_forecasts()
    if data is None:
        return {
            "status": "not_trained",
            "message": "Run python modeling/multi_horizon.py to generate forecasts.",
        }
    years = sorted({f["year"] for c in data["countries"].values() for f in c["forecast"]})
    return {
        "status": "ready",
        "model": MODEL_NAME,
        "countries": len(data["countries"]),
        "last_observed_year": data["last_observed_year"],
        "forecast_years": [years[0], years[-1]],
        "interval": data["interval"],
    }


@app.get("/api/forecasts")
def forecasts():
    data = load_forecasts()
    if data is None:
        raise HTTPException(503, "Forecasts not generated. Run python modeling/multi_horizon.py.")
    return {**data, "metrics": load_metrics()}


@app.get("/")
def homepage():
    index_file = DIST_DIR / "index.html"
    if not index_file.is_file():
        return {"error": "Frontend not built. Run npm run build in frontend."}
    return FileResponse(index_file)


if DIST_DIR.exists():
    app.mount("/", StaticFiles(directory=DIST_DIR), name="frontend")
