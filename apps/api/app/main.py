from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from app.genome import router as genome_router


class HealthResponse(BaseModel):
    status: Literal["ok"]


app = FastAPI(title="TacticalGenome API", version="0.1.0")
app.include_router(genome_router)


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(status="ok")