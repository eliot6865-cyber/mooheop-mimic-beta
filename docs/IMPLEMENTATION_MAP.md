# 구현 추적표

이 문서는 구현 위치와 진행 여부를 추적한다. 원본 규칙을 새로 정의하지 않는다.

| 영역 | 기준 문서 | 현재 상태 |
|---|---|---|
| 행동 처리·규칙 우선순위 | MASTER_SYSTEM_PROMPT.md | 미구현 |
| 능력치·성장·경지 | GAME_RULEBOOK.md | 미구현 |
| 전투·명중·회피·치명타·방어 | GAME_RULEBOOK.md | 미구현 |
| 무공·초식·MP | GAME_RULEBOOK.md, QUICK_GUIDE.md | 미구현 |
| NPC 자율 행동·기연 | MASTER_SYSTEM_PROMPT.md, GAME_RULEBOOK.md, QUICK_GUIDE.md | 미구현 |
| 사건·퀘스트·보상 | GAME_RULEBOOK.md, QUICK_GUIDE.md | 미구현 |
| 물품·소유권·인벤토리 | DATA_SCHEMA_AND_SAVE.md, GAME_RULEBOOK.md | 미구현 |
| 저장·복원·검증·롤백 | DATA_SCHEMA_AND_SAVE.md, MASTER_SYSTEM_PROMPT.md | 미구현 |
| 29개 UI·도감 | UI_AND_CODEX.md | 미구현 |
| 세계·역사·지역·세력 | WORLD_SETTING.md, QUICK_GUIDE.md | 미구현 |
| 캠페인 초기 상태 | CURRENT_SAVE_TEMPLATE.md | 미구현 |

## 구현상 주의
- 원본 문서에서 미확정인 세부 수치·공식·효과는 구현하지 않는다.
- 보상은 해당 조건을 충족할 때 한 번만 지급하며, 아이템 소유권과 보유 상태를 분리한다.
- 저장 상태 변경은 원자적으로 처리하고 실패 시 직전 검증 상태를 유지해야 한다.
- 외부 검증기와 실제 연결되기 전에는 검증 통과를 표시하지 않는다.
- 신규 기능은 추가하지 않는다. 사용자가 승인한 추가 범위는 별도 명세로 먼저 추적한다.
