"""Minimal HTTP entry point.

Game rules and state-changing behavior are intentionally not implemented here.
They will be added only from the approved canonical specifications.
"""

from fastapi import FastAPI

app = FastAPI(
    title="무협 RPG 베타",
    version="0.1.0",
    description="승인된 원본 설정을 기준으로 구축하는 무협 RPG 베타",
)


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
