# Campaign API integration

The API exposes a canonical campaign-start blueprint, authenticated first-character creation, an honest runtime-readiness report, and non-committing character-roll previews.

## Endpoints

- `GET /api/v1/campaign/blueprint`: returns the fixed 900-01-01 자시 start,
  Tang dynasty / Emperor Zhaozong / Guanghua 3, Chang'an and Luoyang, plus
  explicit not-created/not-generated statuses.
- `GET /api/v1/runtime/readiness`: distinguishes an available HTTP API from a
  playable game session and lists the remaining hard integration blockers.
- `POST /api/v1/campaign/initialize`: requires the signed Kakao account session, accepts only one of the eight approved starting backgrounds plus player identity fields, generates supported rolls server-side, and initializes that account's first player state once.
- `POST /api/v1/player/actions/advance-time`: requires an existing authenticated player and the expected current world tick; advances the canonical clock and runs existing NPC/world schedules, rejecting stale requests.
- `POST /api/v1/character/roll-preview`: accepts caller-supplied D100 values,
  resolves the approved talent bands and five independent core stats, and
  returns a preview only. It never generates random numbers or mutates a save.

## Deliberate boundary

The campaign creation endpoint uses the existing canonical `create_initial_campaign` service and the account selected from the verified Kakao cookie; callers cannot choose an account ID or submit arbitrary factions/locations. The five starting entity IDs are generated as UUIDv4 by the existing service. Repeated creation for the same active account is rejected.

The authenticated `AccountSessionRegistry` binds each account to an append-only SQLite autosave session. Campaign creation and canonical world-time actions are persisted before the in-memory state is committed. API responses report `sqlite_autosave_unverified_restore_gated`. A process restart with an unverified save is deliberately blocked with HTTP 503; the application never activates an unverified snapshot. Individual quest/opportunity records, unresolved constitution/yin-yang effects, external save validation, verified-save activation, and rollback remain blockers. `playable_beta` remains false until the remaining boundaries are connected and tested.


## 무기 적성 캐릭터 생성 미리보기 (2026-12-12)

- 캐릭터 생성 미리보기 API는 사용자가 선택한 무기 종류와 직접 제공한 D100 결과가 함께 있을 때 승인된 7단계 무기 적성 구간을 계산한다.
- 무기 종류나 주사위 결과 중 하나만 제공하면 입력을 거부한다. 서버가 주사위를 생성하거나 결과를 저장/확정하지 않는다.
- 적성 판정이 제공되면 해당 항목은 미해결 생성 필드에서 제외한다. 체질·음양·초기 경지·HP/MP·경맥/단전·출신/시작 위치는 미확정으로 유지한다.


## 공개 API 보안 경계 회귀 테스트 (2026-12-12)

- 인증된 계정·활성 GameSession 바인딩이 구현되기 전까지 공개 플레이어/세션 API가 노출되지 않는지 검사한다.
- 공개 POST 경로는 참고 시세·물물교환 가치 비교와 캐릭터 판정 미리보기만 허용하며, 이 경로들은 게임 상태를 변경하지 않는다.
- 새 행동 API를 추가할 때는 먼저 인증·세션 소유권·상태 전이 계약을 구현하고 이 경계 테스트를 의도적으로 갱신해야 한다.


## SQLite 저장본 append-only 무결성 보강 (2026-12-12)

- 저장본 테이블에 UPDATE/DELETE 거부 트리거를 설치해 저장 서비스 외부의 일반 SQL 변경도 데이터베이스가 차단한다.
- 기존 데이터베이스를 다시 열 때도 트리거를 보장하며, 기존 저장본은 유지한다.
- 직접 SQL 갱신·삭제 차단과 재초기화 후 보호 유지에 대한 회귀 테스트를 추가했다.
- 이는 애플리케이션 데이터 무결성 방어다. DB 파일·스키마 자체를 변경할 수 있는 운영자 권한이나 악성 프로세스를 막는 보안 경계는 아니며, 계정 인증을 대체하지 않는다.
- 회귀 테스트: `tests/test_persistence.py`.


## SQLite 동시 저장 경합 검증 (2026-12-12)

- 동일 계정에서 여러 작업자가 같은 저장 ID를 동시에 추가하려 해도 정확히 하나만 성공하고 나머지는 중복 저장으로 거부되는지 검증한다.
- SQLite의 즉시 쓰기 트랜잭션과 복합 기본키가 동시 요청에서도 append-only 규칙을 지키는지 확인한다.
- 이 테스트는 저장소 수준의 경합 무결성만 검증하며, 계정 인증·세션 소유권을 제공하지 않는다.


## Authenticated first-character creation (2026-12-12)

- Added `POST /api/v1/campaign/initialize`, protected by the existing signed Kakao session cookie.
- The endpoint accepts only an approved `background_id`, player name, age, and gender. It rejects extra fields, unknown backgrounds, unauthenticated calls, and a second initialization for the same account.
- Server-side secure randomness supplies the already-approved talent, five core-stat, weapon-affinity, constitution-rarity, and yin-yang rolls. Existing rules and the existing starting-package service produce the validated GameState; no new trait effects or combat values are invented.
- The 29-panel UI now exposes the first-character form only to an authenticated account that has no player character, then loads the read-only player projection after creation.
- Current session storage is explicitly process-local and is reported as such; this is not durable save/restore or a playable-beta declaration.
- Regression coverage: authenticated creation, authentication gate, approved-background validation, one-time creation, UUIDv4 uniqueness, and UI/API contract.
- GitHub Actions run `48963880957`: **785 passed, 0 failed**.


## Authenticated canonical world-time action (2026-12-12)

- Added `POST /api/v1/player/actions/advance-time` as the first public state-changing player action.
- The endpoint requires the signed Kakao account session, an existing player character, a positive integer number of shijin, and the caller's expected world tick. It never accepts an account or character ID from the caller.
- It delegates to `GameSession.advance_time` and the existing canonical calendar/NPC autonomy pipeline; it does not create arbitrary NPC preconditions or skip scheduled processing.
- Stale world-tick requests return HTTP 409 and do not mutate the session. The response is a fresh player read model.
- The UI exposes a one-shijin advance action and updates the displayed player projection after success.
- This route currently uses the same process-local session boundary; it does not claim durable action commits.
- Regression coverage: authenticated action, missing-player rejection, stale-tick atomicity, and UI/API contract.
- GitHub Actions run `48964281116`: **787 passed, 0 failed**.


## Canonical initial NPC/faction world seed (2026-12-12)

- First-character creation now passes the generated player state through `initialize_canonical_world`.
- Seeds the ten public starting NPC profiles listed in `docs/canon/QUICK_GUIDE.md §5.1` and the fourteen martial/organizational factions plus seven historical regional powers described in `docs/canon/WORLD_SETTING.md §3, §6`.
- Each NPC receives a server-generated UUIDv4 identity. Only confirmed public name, alias, occupation, broad activity region, and faction association are stored. Reported realm and public descriptions remain in the codex as reputation, not actual character stats; hidden attributes and schedules are not fabricated.
- The campaign response reports 10 NPCs and 21 faction records.
- Individual quest/opportunity records are intentionally not fabricated: the canon describes their general rules but does not provide named instances, exact locations, prerequisites, deadlines, or rewards.
- Regression coverage: `tests/test_initial_world.py` and authenticated campaign creation assertions.
- CI run `48965521485`: **789 passed, 0 failed**, including browser JavaScript syntax checks.


## 계정별 SQLite 자동 저장 통합 (2026-12-12)

- 인증된 Kakao account_id별 GameSession에 SQLiteSaveStore를 주입한다.
- 최초 캐릭터 생성과 세계 시계 진행은 persist-before-activate로 자동 저장한다.
- 자동 저장본은 UUIDv4 save_id, 계정별 증가 save_version, 직전 저장본 parent_save_id를 가지며 상태는 항상 `미검증`이다.
- 재시작 후 미검증 저장본이 존재하면 새 빈 세션 생성 및 자동 복원을 모두 차단한다. 외부 검증기 연결 전까지 HTTP 503으로 안전하게 중단한다.
- 배포 시 영속 쓰기 디스크와 단일 worker가 필요하다. ephemeral disk 또는 multi-worker 운영은 아직 지원하지 않는다.
