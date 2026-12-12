# 테스트 실행 환경

## 현재 구성

- 워크플로: `.github/workflows/tests.yml`
- 실행 방식: 수동 실행(`workflow_dispatch`) 및 작업 브랜치 `rebuild/canonical-specs-and-foundation` push 시 자동 실행
- 실행기: `ubuntu-latest` 표준 호스팅 실행기
- Python: 실행기 기본 Python 런타임 (프로젝트 요구사항은 3.11 이상)
- 의존성: `pip install -e ".[dev]"`
- 브라우저 JavaScript 구문 검사: `node --check app/static/app.js`, `node --check app/static/character-setup.js`
- 배포 이미지 빌드: `docker build --tag mooheop-mimic-beta:ci .`
- 테스트 명령: `python -m pytest -q`
- 권한: `contents: read`만 부여
- 작업 제한 시간: 10분
- 테스트 결과 artifact 업로드 및 캐시 사용 없음

## 비용·권한 안전성

- 별도 유료 API, 유료 호스팅, 유료 Runner를 연결하지 않는다.
- 워크플로는 표준 GitHub 호스팅 실행기를 사용하며, 저장소의 GitHub Actions 사용량 정책을 따른다.
- CI에는 저장소 읽기 권한만 부여하고 외부 비밀정보나 배포 권한을 주지 않는다.

## 검증 상태

- Python 전체 테스트와 브라우저 JavaScript 구문 검사를 같은 워크플로에서 실행한다.
- 2026-12-12 최신 검증 커밋 `c43934073da45fe47a91208ebf5077e6a890eea7`, CI run `48964598254`: **787 passed, 0 failed**.
- CI 성공은 해당 커밋의 테스트와 JS 구문 검사 통과만 증명하며, 실제 브라우저 시각/접근성 테스트, 배포, 외부 저장 검증, 플레이 가능 베타 완료를 의미하지 않는다.


## 2026-12-12 최신 통합 검증

- CI run `48990393222`, commit `af2c3aebcb53a4d856a21ee514df41e0da56bf06`: **976 passed, 0 failed**.
- 브라우저 JavaScript 문법 검사 통과 및 Python 3.11 배포 Docker 이미지 빌드 통과.
- 통합 테스트는 플레이어 퀘스트 증거 완료·공동 보상 청구와 플레이어 경로 이동·정본 세계 시계·SQLite 연속 저장을 포함한다.
- 이 검증은 실제 무료 호스팅 배포, 외부 검증기, 브라우저 end-to-end 및 운영 지속성 검증을 대신하지 않는다.


## 최신 CI (2026-12-12)

- run `48990763790`, commit `811f335be929ac8fe148d2a6c407bc31fb9d9231`: **978 passed, 0 failed**.
- Browser JavaScript syntax check passed.
- Docker deployment image build passed.
- Included NPC structured quest-goal matching and two core persisted playthrough integration scenarios.


## 저장 검증 sidecar 테스트

- `python -m app.services.save_validator --database /data/wuxia_saves.sqlite3 --all-latest`는 별도 프로세스에서 모든 계정의 최신 미검증 저장본을 검사한다.
- 자동 테스트는 성공 attestation append, stale 저장본 거부, 잘못된 규칙 해시/버전 거부, batch 계정 처리 및 재시작 복원을 확인한다.


## 2026-12-13 컨테이너 감독자 통합 CI

- CI run `48992755342`, commit `6e902f4386069b3cedd4bfc67f3d1173ab79fc0f`: **993 passed, 0 failed**.
- 브라우저 JavaScript 구문 검사 통과.
- Docker 이미지 빌드 통과.
- 컨테이너 시작 감독자의 초기 sidecar 호출 및 API 프로세스 기동 후 `GET /health` smoke test 통과.
- 전체 Python 테스트에 NPC 혼인 퀘스트 연결, NPC 이동 도착 완료 판정, 검증 저장본 롤백 성공·거부, sidecar 주기 감독자 실행 테스트가 포함됐다.
- 이 CI는 무료 호스팅 제공자의 영속 디스크, OAuth 비밀값, 실제 공개 URL, 실제 운영 계정의 지속성까지 검증하지 않는다.


## 2026-12-13 서신 패널 최신 통합 CI

- CI run `48993450791`, commit `2ff25d3803254896ebd3c0798836dbb8a1ced5ca`: **995 passed / 0 failed**.
- Browser JavaScript syntax check passed.
- Docker deployment image build passed.
- Container startup and `GET /health` smoke test passed.
- Added player-message privacy projection tests: only player-originated messages and actually delivered incoming messages are visible; private payloads unknown to the player and third-party messages are hidden.


## 2026-12-13 공개 도감 패널 통합 CI

- CI run `48993701473`, commit `af83604344328c4666567211ac11424957de6b7a`: **997 passed / 0 failed**.
- Browser JavaScript syntax check, Docker image build, container startup and `GET /health` smoke test passed.
- Added privacy regression coverage for public NPC profiles, public faction directory fields, and player-directed relationship visibility.


## 2026-12-13 NPC 퀘스트 이동 및 검증 재시작 종단 테스트

- CI run `48993960883`, commit `a0416187955b7f11886638011710335758efe687`: **998 passed / 0 failed**.
- Added end-to-end flow: authenticated account autosaves → NPC quest-linked route schedule and travel → arrival event → actor-scoped NPC participation/quest completion → validator attestation append → new account registry activates verified latest snapshot.
- Browser JavaScript syntax, Docker image build, container startup, `GET /health` smoke test passed.


## 2026-12-13 전투 준비 패널 CI

- CI run `48994570228`, commit `244e641363e5e324a81c3189f7653bfa3d08225d`: **1000 passed / 0 failed**.
- Browser JavaScript syntax check, Docker image build, container startup and `GET /health` smoke test passed.
- Added read-model regression coverage for active combat context and privacy of opponent hidden stats/information.


## 2026-12-13 세계 현황 패널 CI

- CI run `48994838200`, commit `f9340fa58e0553a37ffa1faa3033d4088795e0e9`: **1001 passed / 0 failed**.
- Browser JavaScript syntax, Docker image build, container startup and `GET /health` smoke test passed.
- Updated legacy world-status panel regression to assert the public-only aggregate: world clock, player location, public NPC/faction directories and public rumors.
