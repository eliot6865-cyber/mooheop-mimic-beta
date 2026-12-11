"""Minimal HTTP entry point.

Game rules and state-changing behavior are intentionally not implemented here.
They will be added only from the approved canonical specifications.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title="무협 RPG 베타",
    version="0.1.0",
    description="승인된 원본 설정을 기준으로 구축하는 무협 RPG 베타",
)


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/ui", tags=["ui"])
def read_game_ui() -> FileResponse:
    """Serve the canonical 29-panel navigation shell; no game data is fabricated."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/", tags=["service"])
def read_root() -> dict[str, str]:
    """Return basic service identity; this does not represent game readiness."""
    return {
        "service": "mooheop-mimic-beta",
        "status": "scaffold",
        "game_status": "not_implemented",
    }


@app.get("/health", tags=["service"])
def health_check() -> dict[str, str]:
    """Report only that this API process can answer requests."""
    return {"status": "ok"}
