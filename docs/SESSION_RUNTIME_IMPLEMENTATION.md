# 세션 런타임 구현 기록

## 구현

`app/services/session.py`의 `GameSession`은 하나의 활성 게임 상태를 직렬화해 관리한다.

- 모든 상태 변경은 lock 안에서 실행한다.
- 전이 함수에는 내부 상태의 깊은 복사본을 전달한다.
- 반환값이 GameState인지 다시 확인하고 Pydantic 검증을 통과한 경우에만 교체한다.
- 예외·잘못된 반환·검증 실패는 기존 상태를 보존한다.
- `expected_world_tick`으로 오래된 화면/요청의 상태 덮어쓰기를 차단한다.
- 일반 행동은 세계 시계를 역행시킬 수 없다.
- canonical world clock을 통한 NPC/세계 진행과 외부 검증 통과 저장본의 복원을 연결한다.

## 미완료 경계

- 세션은 현재 프로세스 메모리에 존재하며 서버 재시작 후 자동 복원되지 않는다.
- 로그인·인증·세션 소유권 검증이 연결되지 않았다.
- 각 행동을 SQLite SaveRecord로 영속 커밋하는 트랜잭션 및 검증기 실행은 아직 연결되지 않았다.
- 실제 외부 검증기 없이 저장본을 검증 통과로 승격하지 않는다.

## 테스트

`tests/test_session.py`에서 성공 전이, 실패 원자성, 잘못된 반환, 낙관적 세계 시계, canonical world clock, 검증 저장본 복원 게이트를 확인한다.


## Trusted player service package surface

- `app.services` exports `GameSession`, all existing session-bound `Player*Actions` adapters, and the read-only player projection functions.
- The adapters bind actions to the player in a trusted in-memory session; callers cannot choose an arbitrary actor ID for player-bound operations.
- The package export is an internal Python service boundary only. It does not add public HTTP routes, authenticate callers, select account sessions, or make the in-memory session durable.
- Authentication, account/session ownership, durable action commits, external validation, and verified restore activation remain explicit readiness blockers.
- `tests/test_public_service_exports.py` guards the package import surface and keeps the read projections discoverable without weakening the HTTP boundary.


## Persist-before-activate session transitions

- `GameSession.apply_and_save` validates an ordinary action, asks a trusted record factory for metadata around the exact candidate state, appends that snapshot to SQLite, and only then replaces the active in-memory state.
- `GameSession.advance_time_and_save` applies the same ordering to canonical world-clock advancement and NPC/world scheduled processing.
- If the transition, GameState validation, SaveRecord validation, snapshot equality check, or SQLite append fails, the live session remains unchanged.
- The record factory receives a detached candidate snapshot. These methods do not execute or impersonate the external validator and never mark a save as verified.

- Newly persisted transition snapshots are restricted to `미검증`, `미연결`, or `검증 대기`; a caller cannot attach a fabricated `검증 통과`, `검증 거부`, or `롤백 완료` result to this path.
- These are trusted server-side primitives. The application authenticates the account and selects its session before passing `account_id`; public HTTP exposure remains action-specific and separately gated.
- Regression tests cover successful action persistence, duplicate save IDs, mismatched record snapshots, canonical time persistence, and preservation of the in-memory state on failure.


## Latest verified snapshot activation

- `GameSession.restore_latest_verified_save` selects the last appended save for the authenticated account and activates it only through the existing external-verification/version/hash gate.
- If the newest snapshot is unverified or mismatched, activation fails and the running session remains unchanged; the method does not silently fall back to an older verified save.
- An account with no saved snapshots receives an explicit not-found result.
- This is verified-save activation, not an implementation of rollback semantics or an external validator.

- Latest-save activation validates the exact SaveRecord returned by the latest-snapshot query rather than querying the database a second time; this prevents a concurrent append from changing which snapshot is actually validated during activation.

- The latest-snapshot path uses `restore_verified_save_record` on the exact detached SaveRecord selected by `latest_save`, avoiding a second lookup between selection and verification.


## Account-bound automatic persistence mode

- `GameSession` can be constructed with all three trusted persistence inputs: `save_store`, an already-authenticated `account_id`, and a caller-supplied `save_record_factory`. Partial configuration is rejected.
- When configured, the existing `apply` and `advance_time` methods automatically use persist-before-activate transitions. Existing player action adapters therefore inherit durable commits without adding account IDs or persistence code to each action.
- The record factory remains responsible for caller-approved save IDs/version/timestamps; no ID-generation policy is invented.
- A failed transition or SQLite append leaves the active state unchanged. Snapshots created by this path remain `미검증` until an actual external validator is connected.
- This is an internal trusted-server mode. It relies on the application to authenticate the account ID and select its session. Only campaign creation and canonical world-time advancement are currently exposed as authenticated state-changing HTTP routes.
- Tests cover automatic action and world-clock persistence, partial/invalid configuration rejection, persistence failure atomicity, and a player progression adapter committing through the configured session.


## Authenticated HTTP player runtime and canonical time action (2026-12-12)

- Kakao-signed session cookies select isolated in-process `GameSession` instances through `AccountSessionRegistry`; callers cannot submit an account ID or player character ID to select a session.
- The first-campaign endpoint initializes the selected account session once. The player read route exposes only the existing player-scoped projection.
- `POST /api/v1/player/actions/advance-time` binds to the same authenticated session, requires the current expected world tick, and delegates to canonical `GameSession.advance_time` so NPC/world schedules run through the existing clock pipeline.
- This HTTP runtime still uses process memory. These routes do not enable SQLite automatic persistence, verified restore, or rollback activation.
- Regression coverage is in `tests/test_kakao_auth.py` and `tests/test_campaign_api.py`; CI run `48964281116`: 787 passed, 0 failed.


## 현재 검증 저장본 활성화·롤백 연결 (2026-12-12)

- 인증 계정 레지스트리는 최신 저장본이 외부 검증 통과 상태이고 정본 규칙 버전·월드 버전·자동 계산한 규칙 해시·설정된 검증기 버전이 일치할 때 재시작 후 자동 활성화한다.
- 정확한 저장본 활성화 API와 롤백 API를 연결했다. 롤백은 새 append-only SaveRecord를 먼저 저장하고 나서 세션 상태를 교체하며, 이전 저장본은 수정하지 않는다.
- 저장 패널은 검증 통과/롤백 완료 상태에만 활성화 및 롤백 버튼을 표시한다.
- 외부 검증기 실행과 실제 attestation 제출, 배포 환경 변수 설정은 미완료다. 따라서 기본 환경에서는 자동 복원과 롤백을 차단한다.
- CI run `48990393222`: 976 passed, Docker build 및 JS syntax 검사 통과.
