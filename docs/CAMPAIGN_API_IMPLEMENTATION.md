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
