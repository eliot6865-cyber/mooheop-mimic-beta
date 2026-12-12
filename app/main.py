"""FastAPI entry point for the canonical wuxia RPG beta."""

from pathlib import Path
import secrets
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, RedirectResponse

from app.services.account_runtime import AccountSessionRegistry

from app.services.kakao_auth import (
    KakaoAuthError,
    OAUTH_STATE_COOKIE_NAME,
    OAUTH_STATE_MAX_AGE_SECONDS,
    SESSION_COOKIE_NAME,
    SESSION_MAX_AGE_SECONDS,
    build_authorization_url,
    create_oauth_state,
    exchange_authorization_code,
    fetch_kakao_account_id,
    issue_session_cookie,
    load_config,
    read_session_cookie,
    verify_oauth_state,
)
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from app.rules.economy import calculate_barter_value_delta_wen, calculate_market_price_wen
from app.rules.character import (
    classify_talent_roll,
    simultaneous_meditation_method_limit,
    resolve_initial_core_stats,
)
from app.rules.combat import classify_weapon_affinity_roll, weapon_affinity_numeric_modifier
from app.rules.calculations import calculate_max_hp

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(
    title="무협 RPG 베타",
    version="0.1.0",
    description="승인된 원본 설정을 기준으로 구축하는 무협 RPG 베타",
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# One isolated in-process GameSession per authenticated Kakao account.
account_sessions = AccountSessionRegistry()


class MarketQuoteRequest(BaseModel):
    """A non-binding market quote from caller-supplied reference indices."""

    model_config = ConfigDict(extra="forbid")

    base_price_wen: Annotated[StrictInt, Field(gt=0)]
    supply_index: Annotated[StrictInt, Field(ge=0, le=100)]
    demand_index: Annotated[StrictInt, Field(ge=0, le=100)]
    regional_price_index_percent: Annotated[StrictInt, Field(ge=50, le=150)] = 100


class BarterCompareRequest(BaseModel):
    """Explicit valuations for a non-binding barter comparison."""

    model_config = ConfigDict(extra="forbid")

    offered_values_wen: list[Annotated[StrictInt, Field(gt=0)]] = Field(min_length=1)
    requested_values_wen: list[Annotated[StrictInt, Field(gt=0)]] = Field(min_length=1)


class RandomCharacterRollPreviewRequest(BaseModel):
    """Requests secure server-generated raw rolls for supported fields only."""

    model_config = ConfigDict(extra="forbid")

    weapon_type: str = Field(min_length=1, max_length=40)

    @model_validator(mode="after")
    def validate_weapon_type(self):
        if not self.weapon_type.strip():
            raise ValueError("weapon_type cannot be blank")
        return self


class CharacterRollPreviewRequest(BaseModel):
    """Accepts explicit raw roll results; it never rolls for clients."""

    model_config = ConfigDict(extra="forbid")

    talent_roll: Annotated[StrictInt, Field(ge=1, le=100)]
    core_stat_rolls: dict[str, StrictInt]
    weapon_type: str | None = None
    weapon_affinity_roll: Annotated[StrictInt, Field(ge=1, le=100)] | None = None
    constitution_roll: Annotated[StrictInt, Field(ge=1, le=1000)] | None = None
    yin_yang_roll: Annotated[StrictInt, Field(ge=1, le=100)] | None = None

    @model_validator(mode="after")
    def validate_weapon_affinity_input(self):
        if (self.weapon_type is None) != (self.weapon_affinity_roll is None):
            raise ValueError("weapon_type and weapon_affinity_roll must be supplied together")
        if self.weapon_type is not None and not self.weapon_type.strip():
            raise ValueError("weapon_type cannot be blank")
        return self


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
    blocker_messages = {
        "durable_account_session_restore": "계정별 런타임 세션은 연결했으나, 외부 검증기를 통과한 저장본의 재시작 복원과 영속적 자동 저장이 남아 있습니다.",
        "character_creation_rules_incomplete": "체질·음양 분류, 초기 경지·MP·경맥/단전, 출신·시작 위치 규칙이 미확정입니다.",
        "campaign_initialization_from_confirmed_character": "확정된 캐릭터로 초기 캠페인과 세계 상태를 생성해야 합니다.",
        "gameplay_action_api_and_ui_integration": "전투·수련·퀘스트·인벤토리 등 실제 행동을 UI와 세션에 연결해야 합니다.",
        "external_save_validator": "외부 저장 검증기가 아직 연결되지 않았습니다.",
        "verified_save_activation_and_rollback": "검증된 저장본의 활성화와 롤백 완료 판정이 필요합니다.",
    }
    blockers = list(blocker_messages)
    return {
        "api": "ready",
        "gameplay_session": "account_bound_in_process",
        "playable_beta": False,
        "blockers": blockers,
        "blocker_messages": blocker_messages,
        "account_session_registry": "ready",
        "account_session_count_in_process": account_sessions.account_count(),
    }


@app.post("/api/v1/economy/market-quote", tags=["economy"])
def market_quote(payload: MarketQuoteRequest) -> dict:
    """Return a reference-only quote; never create or settle a trade."""
    quote = calculate_market_price_wen(
        base_price_wen=payload.base_price_wen,
        supply_index=payload.supply_index,
        demand_index=payload.demand_index,
        regional_price_index_percent=payload.regional_price_index_percent,
    )
    return {
        "quote_wen": quote,
        "base_price_wen": payload.base_price_wen,
        "supply_index": payload.supply_index,
        "demand_index": payload.demand_index,
        "regional_price_index_percent": payload.regional_price_index_percent,
        "reference_only": True,
    }


@app.post("/api/v1/economy/barter-compare", tags=["economy"])
def barter_compare(payload: BarterCompareRequest) -> dict:
    """Compare caller-supplied values without accepting or settling an exchange."""
    delta = calculate_barter_value_delta_wen(
        offered_values_wen=payload.offered_values_wen,
        requested_values_wen=payload.requested_values_wen,
    )
    return {
        "offered_total_wen": sum(payload.offered_values_wen),
        "requested_total_wen": sum(payload.requested_values_wen),
        "offered_minus_requested_wen": delta,
        "reference_only": True,
    }


@app.post("/api/v1/character/roll-preview", tags=["character"])
def preview_character_rolls(payload: CharacterRollPreviewRequest) -> dict:
    """Resolve only canonical D100 fields already supported by the rule engine."""
    talent = classify_talent_roll(payload.talent_roll)
    try:
        core_stats = resolve_initial_core_stats(payload.core_stat_rolls)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    weapon_affinity = None
    if payload.weapon_affinity_roll is not None:
        grade = classify_weapon_affinity_roll(payload.weapon_affinity_roll)
        modifier = weapon_affinity_numeric_modifier(grade)
        weapon_affinity = {
            "weapon_type": payload.weapon_type,
            "roll": payload.weapon_affinity_roll,
            "grade": grade.value,
            "modifier": {
                "hit_bonus_percentage_points": modifier.hit_bonus_percentage_points,
                "damage_bonus_percent": str(modifier.damage_bonus_percent),
            },
        }
    unresolved = [
        "constitution", "yin_yang", "weapon_affinity", "realm_and_substage",
        "hp_and_mp", "meridians_and_dantian", "origin_and_starting_location",
    ]
    if weapon_affinity is not None:
        unresolved.remove("weapon_affinity")
    creation_field_status = {
        "talent": {
            "status": "resolved",
            "detail": "정본의 D100 구간표로 재능 등급을 판정했습니다.",
        },
        "core_stats": {
            "status": "resolved",
            "detail": "STR·AGI·STA·DUR·SENSE 독립 D100 결과를 초기 능력치로 반영했습니다.",
        },
        "weapon_affinity": {
            "status": "resolved" if weapon_affinity is not None else "unresolved",
            "detail": (
                "선택한 무기 종류에 대한 정본 적성표와 보정값을 적용했습니다."
                if weapon_affinity is not None
                else "무기 종류와 적성 D100 판정이 필요합니다."
            ),
        },
        "constitution": {
            "status": "raw_roll_only" if payload.constitution_roll is not None else "unresolved",
            "detail": "D1000 체질 희귀도 원시값만 확보했으며 체질 종류·효과 분류는 아직 적용하지 않았습니다.",
        },
        "yin_yang": {
            "status": "raw_roll_only" if payload.yin_yang_roll is not None else "unresolved",
            "detail": "D100 원시값만 확보했으며 음양 유형별 출현 구간·효과 규칙은 아직 적용하지 않았습니다.",
        },
        "realm_and_substage": {
            "status": "unresolved",
            "detail": "신규 캐릭터의 초기 경지·세부 단계 결정 규칙이 필요합니다.",
        },
        "hp_and_mp": {
            "status": "partial",
            "detail": "HP의 STA 반영분만 계산했습니다. 경지·체질·영구 보정과 초기 MP 산정이 남아 있습니다.",
        },
        "meridians_and_dantian": {
            "status": "unresolved",
            "detail": "초기 경맥·단전 수치와 생성 규칙이 필요합니다.",
        },
        "origin_and_starting_location": {
            "status": "unresolved",
            "detail": "플레이어 정체성·배경 선택 및 출신·시작 위치 결정이 필요합니다.",
        },
    }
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
        "weapon_affinity": weapon_affinity,
        "unclassified_rolls": {
            key: value for key, value in {
                "constitution": (
                    {"die": "D1000", "roll": payload.constitution_roll}
                    if payload.constitution_roll is not None else None
                ),
                "yin_yang": (
                    {"die": "D100", "roll": payload.yin_yang_roll}
                    if payload.yin_yang_roll is not None else None
                ),
            }.items() if value is not None
        },
        "hp_preview": {
            "sta_component": core_stats["STA"] * 2,
            "base_before_unresolved_bonuses": calculate_max_hp(
                sta=core_stats["STA"], realm_bonus=0,
                constitution_bonus=0, permanent_bonus=0,
            ),
            "unresolved_components": ["realm_bonus", "constitution_bonus", "permanent_bonus"],
            "final_max_hp": None,
            "formula": "100 + (STA * 2) + realm_bonus + constitution_bonus + permanent_bonus",
            "preview_only": True,
        },
        "unresolved_creation_fields": unresolved,
        "creation_field_status": creation_field_status,
    }


@app.post("/api/v1/character/roll-preview/random", tags=["character"])
def preview_random_character_rolls(payload: RandomCharacterRollPreviewRequest) -> dict:
    """Roll supported raw dimensions securely; this is still preview-only."""
    generated = CharacterRollPreviewRequest(
        talent_roll=secrets.randbelow(100) + 1,
        core_stat_rolls={
            stat: secrets.randbelow(100) + 1
            for stat in ("STR", "AGI", "STA", "DUR", "SENSE")
        },
        weapon_type=payload.weapon_type,
        weapon_affinity_roll=secrets.randbelow(100) + 1,
        constitution_roll=secrets.randbelow(1000) + 1,
        yin_yang_roll=secrets.randbelow(100) + 1,
    )
    result = preview_character_rolls(generated)
    result["roll_source"] = "server_secure_random"
    result["committed"] = False
    result["preview_only"] = True
    return result


@app.get("/api/v1/auth/kakao/login", tags=["auth"])
def kakao_login():
    """Start Kakao OAuth; the signed state cookie protects the callback from CSRF."""
    try:
        config = load_config()
    except KakaoAuthError as exc:
        raise HTTPException(status_code=503, detail="Kakao login is not configured") from exc
    state = create_oauth_state(config)
    response = RedirectResponse(build_authorization_url(config, state), status_code=302)
    response.set_cookie(
        OAUTH_STATE_COOKIE_NAME,
        state,
        max_age=OAUTH_STATE_MAX_AGE_SECONDS,
        httponly=True,
        secure=config.cookie_secure,
        samesite="lax",
        path="/api/v1/auth/kakao",
    )
    return response


@app.get("/api/v1/auth/kakao/callback", tags=["auth"])
def kakao_callback(request: Request):
    """Exchange the one-time authorization code and establish a local account session."""
    try:
        config = load_config()
    except KakaoAuthError as exc:
        raise HTTPException(status_code=503, detail="Kakao login is not configured") from exc
    state = request.query_params.get("state")
    cookie_state = request.cookies.get(OAUTH_STATE_COOKIE_NAME)
    if not verify_oauth_state(state, cookie_state, config):
        raise HTTPException(status_code=400, detail="Invalid or expired Kakao login state")
    if request.query_params.get("error"):
        raise HTTPException(status_code=401, detail="Kakao login was not completed")
    code = request.query_params.get("code")
    if not code:
        raise HTTPException(status_code=400, detail="Kakao authorization code is missing")
    try:
        access_token = exchange_authorization_code(code, config)
        account_id = fetch_kakao_account_id(access_token)
    except KakaoAuthError as exc:
        raise HTTPException(status_code=502, detail="Kakao authentication could not be completed") from exc
    response = RedirectResponse("/ui", status_code=303)
    response.set_cookie(
        SESSION_COOKIE_NAME,
        issue_session_cookie(account_id, config),
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        secure=config.cookie_secure,
        samesite="lax",
        path="/",
    )
    response.delete_cookie(OAUTH_STATE_COOKIE_NAME, path="/api/v1/auth/kakao")
    return response


@app.get("/api/v1/auth/me", tags=["auth"])
def authenticated_account(request: Request) -> dict:
    """Return the authenticated local account identity without exposing Kakao tokens."""
    try:
        config = load_config()
    except KakaoAuthError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured") from exc
    account_id = read_session_cookie(request.cookies.get(SESSION_COOKIE_NAME), config)
    if account_id is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return {"authenticated": True, "account_id": account_id, "provider": "kakao"}


def _require_authenticated_account(request: Request) -> str:
    """Resolve the local account identity from the signed HttpOnly cookie."""
    try:
        config = load_config()
    except KakaoAuthError as exc:
        raise HTTPException(status_code=503, detail="Authentication is not configured") from exc
    account_id = read_session_cookie(request.cookies.get(SESSION_COOKIE_NAME), config)
    if account_id is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return account_id


@app.get("/api/v1/game/session", tags=["runtime"])
def get_account_game_session(request: Request) -> dict:
    """Select the caller's isolated runtime session; never accept account IDs from input."""
    account_id = _require_authenticated_account(request)
    session = account_sessions.get_or_create(account_id)
    state = session.snapshot()
    return {
        "account_id": account_id,
        "session_bound": True,
        "player_created": state.player is not None,
        "world_tick_shijin": state.world_tick_shijin,
        "persistence": "process_memory_until_verified_save_activation_is_connected",
    }


@app.get("/api/v1/player/view", tags=["player"])
def get_authenticated_player_view(request: Request) -> dict:
    """Return the authenticated account's player projection, if character creation exists."""
    account_id = _require_authenticated_account(request)
    session = account_sessions.get_or_create(account_id)
    try:
        return session.read_player_view()
    except ValueError as exc:
        raise HTTPException(status_code=409, detail="Player character has not been created") from exc


@app.post("/api/v1/auth/logout", tags=["auth"])
def logout():
    """Clear the local signed session cookie."""
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return response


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
