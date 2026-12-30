import os
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.genome import router as genome_router


class HealthResponse(BaseModel):
    status: Literal["ok"]


app = FastAPI(title="TacticalGenome API", version="0.1.0")
app.include_router(genome_router)


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(status="ok")


_REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
_configured_web_dist = os.environ.get("TG_WEB_DIST")
_WEB_DIST = Path(_configured_web_dist or _REPOSITORY_ROOT / "apps" / "web" / "dist").expanduser()
if not _WEB_DIST.is_absolute():
    _WEB_DIST = _REPOSITORY_ROOT / _WEB_DIST
_WEB_DIST = _WEB_DIST.resolve()

if _WEB_DIST.is_dir():
    app.mount("/", StaticFiles(directory=_WEB_DIST, html=True), name="web")
elif _configured_web_dist:
    raise RuntimeError("TG_WEB_DIST must point to an existing built web directory.")
