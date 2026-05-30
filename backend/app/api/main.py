from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes.trip import router as trip_router
from app.config import get_settings

settings = get_settings()
ROOT_DIR = Path(__file__).resolve().parents[3]
FRONTEND_DIR = ROOT_DIR / "frontend"
DIST_DIR = FRONTEND_DIR / "dist"
DIST_ASSETS_DIR = DIST_DIR / "assets"
DIST_INDEX_HTML = DIST_DIR / "index.html"

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Smart Travel Assistant backend API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "env": settings.app_env}


app.include_router(trip_router, prefix="/api")

if DIST_ASSETS_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(DIST_ASSETS_DIR)), name="assets")


@app.get("/", include_in_schema=False)
async def root():
    if DIST_INDEX_HTML.exists():
        return RedirectResponse(url="/app")
    return RedirectResponse(url="/docs")


@app.get("/app", include_in_schema=False)
@app.get("/app/{full_path:path}", include_in_schema=False)
async def app_page(full_path: str = ""):
    del full_path
    if DIST_INDEX_HTML.exists():
        return FileResponse(str(DIST_INDEX_HTML))
    return RedirectResponse(url="/docs")
