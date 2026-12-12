# 무협 RPG 베타

승인된 7개 원본 설정집을 기준으로 재구축하는 무협 RPG 베타 프로젝트다.

## 원본 기준 문서

원본은 `docs/canon/`에 보존한다. 원본 문서는 수정하지 않으며 승인된 추가사항은 별도 문서로 관리한다.

## 현재 상태

현재는 공통 데이터 모델, 일부 핵심 계산/상태 전이, NPC 자율 행동 기초, 물품 취득 및 소유권·보유자·보관 위치 이전의 원자 전이, 계정 namespace별 SQLite 저장/조회 기반이 구현되어 있다. 최근 승인된 확장 규칙은 docs/APPROVED_RULES_ADDENDUM_2026-12-11.md에 별도 기록한다. 이전 대화/통합 규칙 자료와 대조한 1차 누락 감사는 docs/audits/LEGACY_FEATURE_GAP_AUDIT.md에 기록했다. 2026-12-12 최신 CI에서 399개 테스트 통과(실패 0건, 경고 1건)를 확인했다. 전투 전체 상태 기계·NPC 목표 자동 계획 및 현장 기연 목표 생성, 정보 전달 계획 실행, 퀘스트 공동 화폐·실물 보상 원장 및 기여도 기반 실물 보상 지급, 기연 실물 보상 지급, 출생일 기반 나이 갱신, 사건 기반 관계 축 갱신, 세션 스냅샷 SQLite 저장 연동, 기존 NPC 정보 전달 계획의 자율 목표 자동 생성·대기 후 재시도, 1대1 전투의 HP 0 참가·행동 차단이 구현되었다. 세력 단위 정보전·퀘스트 개인별 고유 보상 조건·29개 UI의 실제 게임 데이터 연동·도감 기능·계정 인증·외부 검증기·검증된 저장본 활성화/실제 롤백은 아직 구현되지 않았다. 29개 UI 공통 탐색 셸은 `/ui`에서 제공한다. 외부 검증기도 연결되지 않았다.

## 승인 규칙 추가 명세\n\n최근 승인된 캐릭터 잠재력, 무공 상성·창안, 환경 전투, 부상·치료, 퀘스트·보상, NPC 정보전, 경제·세력, 세계 사건·생애·가족, 지역·신분 규칙은 [docs/APPROVED_RULES_ADDENDUM_2026-12-11.md](docs/APPROVED_RULES_ADDENDUM_2026-12-11.md)에 기록한다.\n\n## 로컬 실행

Python 3.11 이상:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

- 서비스 확인: `GET /`
- 프로세스 상태 확인: `GET /health`

## 테스트

```bash
pytest
```

## 개발 원칙

- 승인된 규칙만 구현한다.
- 원본에 없는 게임 규칙·수치·기능을 임의로 추가하지 않는다.
- 실제 외부 검증기 미연결 상태를 명확히 표시한다.
- 무료 도구만 사용하며 유료 서비스는 사전 승인 없이 사용하지 않는다.

진행 현황: [docs/REBUILD_STATUS.md](docs/REBUILD_STATUS.md)
구현 추적: [docs/IMPLEMENTATION_MAP.md](docs/IMPLEMENTATION_MAP.md)
