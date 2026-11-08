from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


app = FastAPI(title="ClimateRisk AI API")
DIST_DIR = Path(__file__).resolve().parent / "dist"


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_ready": False,
    }


@app.get("/model-status")
def model_status():
    return {
        "status": "not_trained",
        "message": "Connect the trained scikit-learn model later.",
    }


@app.get("/")
def homepage():
    index_file = DIST_DIR / "index.html"
    if not index_file.is_file():
        return {
            "error": "Frontend not built. Run npm run build in frontend."
        }
    return FileResponse(index_file)


if DIST_DIR.exists():
    app.mount("/", StaticFiles(directory=DIST_DIR), name="frontend")
