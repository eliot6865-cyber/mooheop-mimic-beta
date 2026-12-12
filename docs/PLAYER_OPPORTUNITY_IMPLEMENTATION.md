# 플레이어 기연 현장 발견 구현 명세

## 권한과 범위

플레이어는 발견 대상인 기연 ID만 선택한다. 발견 주체는 인증된 GameSession의 플레이어로 결정하며, 발견 시각·사건 ID·발견 수단은 서버가 생성한다. 클라이언트는 발견 성공, 위치, 시각, 발견 수단, 보상 ID를 제출할 수 없다.

## 발견 조건

- 기연 레코드가 실제 GameState에 존재해야 한다.
- 현재 세계 시진이 `available_from_shijin` 이상이고, `expires_at_shijin`이 있다면 현재 시진은 만료 시각보다 이전이어야 한다.
- 현재 플레이어 위치가 기연의 정본 `location_id`와 일치해야 한다. 소문이나 비공개 정보만 보유했다고 현장 발견으로 취급하지 않는다.
- 현재 베타에서 구현된 발견 전제는 정본 초기 배치에 사용된 `opportunity_open`이다. 다른 precondition key는 조건을 추정하지 않고 거부한다.
- 이미 획득된 기연은 재발견할 수 없고, 같은 플레이어의 중복 발견도 허용하지 않는다. 다른 NPC가 발견했더라도 플레이어가 아직 발견하지 않았다면 자신의 현장 발견 기록은 별도로 남길 수 있다.

## 결과와 비공개 정보 보호

- `OpportunityDiscoveryRecord`에 플레이어 ID, 현재 세계 시진, 서버 사건 ID, 발견 수단 `현장`을 기록한다.
- `기연 현장 발견` 사건은 현재 지역과 발견 사실만 기록한다.
- 발견은 획득과 다르다. 별도 획득 행동은 플레이어 본인의 현장 발견을 요구하며, 서버가 기존 `record_opportunity_acquisition` 전이를 호출한다. 보상 템플릿은 클라이언트가 지정할 수 없고, 정본 보상 정의만 인벤토리에 귀속/보유 상태로 추가된다. 보상 정보는 실제 획득 이후 플레이어 인벤토리/기연 일지에서 확인된다.
- 잘못된 위치, 이용 가능 시기 전/후, 미지원 전제, 중복 요청, 오래된 world tick은 GameSession을 변경하지 않는다.

## API와 UI

- `POST /api/v1/player/actions/opportunities/discover`: `opportunity_id`, `expected_world_tick`만 받는다. 추가 필드는 거부한다.
- `POST /api/v1/player/actions/opportunities/acquire`: 같은 두 필드만 받는다. 플레이어 본인의 현장 발견, 현재 위치, 이용 가능 시기 및 정본 보상 참조를 서버에서 검증하고 보상 아이템을 지급한다.
- Kakao 인증 계정의 플레이어 세션에만 연결된다.
- UI 기연·비밀 탐색 패널에서 기연 ID를 제출하고 서버 검증 결과와 갱신된 개인 기연 일지를 확인한다.

## 검증

- `tests/test_player_opportunity_actions.py`: 현장 발견/획득, 정본 보상 아이템 소유권·보유자·취득 사건, 위치 불일치, 공개 시기 전/후, 미지원 전제, 중복 발견/획득, stale tick의 원자적 거부를 검증한다.
- `tests/test_campaign_api.py`: 인증 행동 API의 정상 발견과 클라이언트 source/reward 위조 거부를 검증한다.
- CI run `48981989447`, commit `7915bccd83359f30d2028fc192c390a679331105`: **922 passed, 0 failed**; browser JavaScript syntax check passed.

## 별도 구현이 필요한 범위

현장 발견 이후 조사·감정·해독·잠금 해제·보상 획득은 발견과 별개의 행동이다. 해당 기연의 실제 조건·보상 정의와 서버 판정이 연결되기 전까지 자동으로 완료하거나 아이템을 지급하지 않는다.
