# 구현 추적표

이 문서는 구현 위치와 진행 여부를 추적한다. 원본 규칙을 새로 정의하지 않는다. 전체 규칙 대조 결과는 docs/audits/CANONICAL_RULE_AUDIT.md를 기준으로 한다.

| 영역 | 기준 문서 | 현재 상태 |
|---|---|---|
| 행동 처리·규칙 우선순위 | MASTER_SYSTEM_PROMPT.md | 미구현 |
| 능력치·성장·경지 | GAME_RULEBOOK.md | 기초 계산 일부 구현 / 캐릭터 생성·XP 전이·경지 돌파·통찰·경맥/단전 성장 미구현 |
| 전투·명중·회피·치명타·방어 | GAME_RULEBOOK.md, WEAPON_AFFINITY_RULE.md | AP·단일 공격 helper 일부 / 적성 D100 7등급 복원·제한 보정 / 독립 회피·전투 흐름 미구현 / 테스트 미확인 |
| 무공·초식·MP | GAME_RULEBOOK.md, QUICK_GUIDE.md | 데이터 계약·계산 연결 구현 / 개별 초식 데이터는 수치 미확정 |
| NPC 자율 행동·기연 | MASTER_SYSTEM_PROMPT.md, GAME_RULEBOOK.md, QUICK_GUIDE.md | 미구현 (이전 저장소 구현 보고는 현재 코드로 확인되지 않음) |
| 사건·퀘스트·보상 | GAME_RULEBOOK.md, QUICK_GUIDE.md | 모델 일부만 존재 / 상태 전이·보상 1회성·전리품/기연 통합 미구현 |
| 물품·소유권·인벤토리 | DATA_SCHEMA_AND_SAVE.md, GAME_RULEBOOK.md | ItemRecord 기초 모델만 존재 / 원장·획득·귀속·원자적 보상 미구현 |
| 저장·복원·검증·롤백 | DATA_SCHEMA_AND_SAVE.md, MASTER_SYSTEM_PROMPT.md | 미구현 |
| 29개 UI·도감 | UI_AND_CODEX.md | 미구현 |
| 세계·역사·지역·세력 | WORLD_SETTING.md, QUICK_GUIDE.md | 미구현 |
| 캠페인 초기 상태 | CURRENT_SAVE_TEMPLATE.md | 미구현 |
| 공통 도메인 데이터 계약 | DATA_SCHEMA_AND_SAVE.md, GAME_RULEBOOK.md | 기초 모델 구현 + 캐릭터 핵심 능력치 키/XP/HP·MP/아이템 수량 검증 + 캐릭터·무공·초식 ID 중복 검증 추가 / 최신 전체 테스트 실행 미확인 |
| 무공·초식 데이터 계약 | GAME_RULEBOOK.md, QUICK_GUIDE.md | MartialArtRecord·TechniqueRecord 추가 / 실행 테스트 미확인 |
| 무기 적성 데이터 계약 | GAME_RULEBOOK.md, WEAPON_AFFINITY_RULE.md | WeaponAffinityRecord(무기 종류·7단계 적성 등급·D100 roll) 및 전투 보정 연결 / 실행 테스트 미확인 |
| 명시된 핵심 계산 규칙 | GAME_RULEBOOK.md 및 승인 통합 규칙 | HP/MP·성장·전투 계산 일부 구현 / 최대 HP 소경지·최대 MP·HP 회복 추가 / 성장·상태 전이 미구현 / 최신 테스트 미확인 |
| 계정·인증·계정별 데이터 격리 | 별도 제품 기능(원본 7개 문서 외) | 미착수 / 인증 방식 미확정 |

## 이전 대화·기능 누락 감사

전체 대조 기록은 docs/audits/LEGACY_FEATURE_GAP_AUDIT.md를 참조한다. 이전 저장소의 구현 보고는 현재 저장소에서 검증되지 않았으므로 완료로 계산하지 않는다.

## 단계별 구현 보완 기록\n\n- 2026-12-11: 무기 적성 7단계 D100 분류와 명중/피해 보정 추가.\n- 2026-12-11: 최대 HP 소경지 보정, 최대 MP 공식, HP 휴식/수면 회복 계산 추가. 시진 흐름 및 캐릭터 상태 변경과의 통합은 미완료.\n- 무기 품질별 공격력 표/기본 공격 피해 공식은 승인된 세부 값이 확인되지 않아 구현하지 않는다. B-18 초안의 품질별 수치 표는 승인 근거가 없고 원본 품질 원칙과 충돌하므로 제외한다.\n\n- 2026-12-11: CharacterRecord의 핵심 능력치 키 제한, XP 비음수, HP/MP·아이템 수량 비음수 검증을 추가하고 GameState의 무공/초식 ID 중복 검증을 추가했다. 테스트 케이스도 추가했으나 최신 브랜치 전체 실행은 아직 확인되지 않았다.\n\n## 구현상 주의
- 원본 문서에서 미확정인 세부 수치·공식·효과는 구현하지 않는다.
- 보상은 해당 조건을 충족할 때 한 번만 지급하며, 아이템 소유권과 보유 상태를 분리한다.
- 저장 상태 변경은 원자적으로 처리하고 실패 시 직전 검증 상태를 유지해야 한다.
- 외부 검증기와 실제 연결되기 전에는 검증 통과를 표시하지 않는다.
- 신규 기능은 추가하지 않는다. 사용자가 승인한 추가 범위는 별도 명세로 먼저 추적한다.
- 데이터 모델은 원본에 정의된 필드만 포함한다. 미확정 필드는 확정 데이터인 것처럼 채우지 않는다.
- ID는 중복 검증을 위해 불투명한 문자열로 취급하며, 발급 형식·알고리즘은 확정 전까지 구현하지 않는다.


## 승인 보완 규칙

- `docs/WEAPON_AFFINITY_RULE.md`: 사용자 승인 무기 적성 7등급 D100 분류 및 제한적 명중·피해 보정. 원본 설정집 7개는 변경하지 않는다.
