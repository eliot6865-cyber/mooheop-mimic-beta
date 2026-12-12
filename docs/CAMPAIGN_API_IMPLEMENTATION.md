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
