"""FastAPI entry point for the canonical wuxia RPG beta."""

from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from app.rules.character import (
    classify_talent_roll,
    simultaneous_meditation_method_limit,
    resolve_initial_core_stats,
)

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title="무협 RPG 베타",
    version="0.1.0",
    description="승인된 원본 설정을 기준으로 구축하는 무협 RPG 베타",
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class CharacterRollPreviewRequest(BaseModel):
    """Only accepts explicitly supplied D100 results; it never rolls for clients."""

    model_config = ConfigDict(extra="forbid")

    talent_roll: Annotated[StrictInt, Field(ge=1, le=100)]
    core_stat_rolls: dict[str, StrictInt]


@app.get("/ui", tags=["ui"])
def read_game_ui() -> FileResponse:
    """Serve the canonical 29-panel navigation shell."""
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/v1/campaign/blueprint", tags=["campaign"])
def campaign_blueprint() -> dict:
    """Expose only fixed campaign-start facts from the canonical save template."""
    return {
        "rule_version": "1.1",
        "world_version": "2.0",
        "start": {
            "gregorian": "0900-01-01T23:00:00",
            "shijin": "자시",
            "dynasty": "당",
            "emperor": "당 소종 이엽",
            "reign": "광화 3년",
            "capital": "장안",
            "secondary_capital": "낙양",
        },
        "player_character": "not_created",
        "starting_location": "requires_character_background",
        "initial_world_state": "not_generated",
        "external_validator": "not_connected",
    }


@app.get("/api/v1/runtime/readiness", tags=["runtime"])
def runtime_readiness() -> dict:
    """Report real integration boundaries; never imply that scaffold is playable."""
    blockers = [
        "authenticated_account_identity",
        "campaign_initialization_from_confirmed_character",
        "external_save_validator",
        "verified_save_activation_and_rollback",
    ]
    return {
        "api": "ready",
        "gameplay_session": "not_ready",
        "playable_beta": False,
        "blockers": blockers,
    }


@app.post("/api/v1/character/roll-preview", tags=["character"])
def preview_character_rolls(payload: CharacterRollPreviewRequest) -> dict:
    """Resolve only canonical D100 fields already supported by the rule engine."""
    talent = classify_talent_roll(payload.talent_roll)
    try:
        core_stats = resolve_initial_core_stats(payload.core_stat_rolls)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {
        "committed": False,
        "preview_only": True,
        "talent": {
            "roll": payload.talent_roll,
            "grade": talent.value,
            "simultaneous_meditation_method_limit":
                simultaneous_meditation_method_limit(talent),
        },
        "core_stats": {
            stat: {"roll": roll, "value": core_stats[stat]}
            for stat, roll in payload.core_stat_rolls.items()
        },
        "unresolved_creation_fields": [
            "constitution",
            "yin_yang",
            "weapon_affinity",
            "realm_and_substage",
            "hp_and_mp",
            "meridians_and_dantian",
            "origin_and_starting_location",
        ],
    }


@app.get("/", tags=["service"])
def read_root() -> dict[str, str]:
    return {
        "service": "mooheop-mimic-beta",
        "status": "api_ready",
        "game_status": "not_playable",
    }


@app.get("/health", tags=["service"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
