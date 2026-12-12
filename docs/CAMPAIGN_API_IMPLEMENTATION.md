# Campaign API integration

The API now exposes a canonical campaign-start blueprint, an honest runtime-readiness
report, and a non-committing character-roll preview.

## Endpoints

- `GET /api/v1/campaign/blueprint`: returns the fixed 900-01-01 자시 start,
  Tang dynasty / Emperor Zhaozong / Guanghua 3, Chang'an and Luoyang, plus
  explicit not-created/not-generated statuses.
- `GET /api/v1/runtime/readiness`: distinguishes an available HTTP API from a
  playable game session and lists the remaining hard integration blockers.
- `POST /api/v1/character/roll-preview`: accepts caller-supplied D100 values,
  resolves the approved talent bands and five independent core stats, and
  returns a preview only. It never generates random numbers or mutates a save.

## Deliberate boundary

The campaign blueprint is not a generated campaign. Character constitution,
yin-yang, weapon affinity, cultivation realm, HP/MP, meridians/dantian, origin,
and starting location remain unresolved in the current creation contract.
The endpoint therefore cannot create or persist a character.

The API does not create a global in-memory session, trust a caller-supplied
account identifier, or claim an external validator ran. Authenticated account
identity, full campaign initialization, external save validation, and verified
save activation/rollback must exist before the beta can be described as playable.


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
