# 구현 추적표

이 문서는 구현 위치와 진행 여부를 추적한다. 원본 규칙을 새로 정의하지 않는다. 전체 규칙 대조 결과는 docs/audits/CANONICAL_RULE_AUDIT.md를 기준으로 한다.

| 영역 | 기준 문서 | 현재 상태 |
|---|---|---|
| 행동 처리·규칙 우선순위 | MASTER_SYSTEM_PROMPT.md | 미구현 |
| 능력치·성장·경지 | GAME_RULEBOOK.md | 미구현 |
| 전투·명중·회피·치명타·방어 | GAME_RULEBOOK.md, WEAPON_AFFINITY_RULE.md | 계산 연결 구현 / 무기 적성 5등급 보정 추가 / 실행 테스트 미확인 |
| 무공·초식·MP | GAME_RULEBOOK.md, QUICK_GUIDE.md | 데이터 계약·계산 연결 구현 / 개별 초식 데이터는 수치 미확정 |
| NPC 자율 행동·기연 | MASTER_SYSTEM_PROMPT.md, GAME_RULEBOOK.md, QUICK_GUIDE.md | 미구현 |
| 사건·퀘스트·보상 | GAME_RULEBOOK.md, QUICK_GUIDE.md | 미구현 |
| 물품·소유권·인벤토리 | DATA_SCHEMA_AND_SAVE.md, GAME_RULEBOOK.md | 미구현 |
| 저장·복원·검증·롤백 | DATA_SCHEMA_AND_SAVE.md, MASTER_SYSTEM_PROMPT.md | 미구현 |
| 29개 UI·도감 | UI_AND_CODEX.md | 미구현 |
| 세계·역사·지역·세력 | WORLD_SETTING.md, QUICK_GUIDE.md | 미구현 |
| 캠페인 초기 상태 | CURRENT_SAVE_TEMPLATE.md | 미구현 |
| 공통 도메인 데이터 계약 | DATA_SCHEMA_AND_SAVE.md, GAME_RULEBOOK.md | 모델 구현 완료 / 테스트 7개 통과 |
| 무공·초식 데이터 계약 | GAME_RULEBOOK.md, QUICK_GUIDE.md | MartialArtRecord·TechniqueRecord 추가 / 실행 테스트 미확인 |
| 무기 적성 데이터 계약 | GAME_RULEBOOK.md, WEAPON_AFFINITY_RULE.md | WeaponAffinityRecord(무기 종류·적성 등급) 및 전투 보정 연결 / 실행 테스트 미확인 |
| 명시된 핵심 계산 규칙 | GAME_RULEBOOK.md | 구현 완료 / 계산 테스트 15개 통과; AP·최대 MP 등 미확정 항목 보류 |
| 계정·인증·계정별 데이터 격리 | 별도 제품 기능(원본 7개 문서 외) | 미착수 / 인증 방식 미확정 |

## 구현상 주의
- 원본 문서에서 미확정인 세부 수치·공식·효과는 구현하지 않는다.
- 보상은 해당 조건을 충족할 때 한 번만 지급하며, 아이템 소유권과 보유 상태를 분리한다.
- 저장 상태 변경은 원자적으로 처리하고 실패 시 직전 검증 상태를 유지해야 한다.
- 외부 검증기와 실제 연결되기 전에는 검증 통과를 표시하지 않는다.
- 신규 기능은 추가하지 않는다. 사용자가 승인한 추가 범위는 별도 명세로 먼저 추적한다.
- 데이터 모델은 원본에 정의된 필드만 포함한다. 미확정 필드는 확정 데이터인 것처럼 채우지 않는다.
- ID는 중복 검증을 위해 불투명한 문자열로 취급하며, 발급 형식·알고리즘은 확정 전까지 구현하지 않는다.


## 승인 보완 규칙

- `docs/WEAPON_AFFINITY_RULE.md`: 사용자 승인 무기 적성 5등급 및 제한적 명중·피해 보정. 원본 설정집 7개는 변경하지 않는다.
