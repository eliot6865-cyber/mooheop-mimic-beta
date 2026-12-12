# 카카오 로그인 구현

## 구현 범위

- 카카오 OAuth 2.0 Authorization Code 흐름을 사용한다.
- `GET /api/v1/auth/kakao/login`은 로그인 페이지로 이동시키고, 서명된 OAuth state 쿠키로 콜백 CSRF를 방어한다.
- `GET /api/v1/auth/kakao/callback`은 일회용 authorization code를 토큰으로 교환하고, 카카오 사용자 정보 API에서 앱 범위 사용자 ID만 가져온다.
- 로컬 계정 식별자는 `kakao:{app_scoped_user_id}` 형식이다. 이메일·닉네임 등 추가 개인정보는 요청하거나 저장하지 않는다.
- 카카오 access token/refresh token은 게임 계정이나 저장 데이터에 저장하지 않는다.
- 로그인 세션은 HMAC-SHA256 서명된 HttpOnly 쿠키이며 30일 후 만료한다. 로그아웃은 쿠키를 삭제한다.
- OAuth state 쿠키는 10분 후 만료한다.
- 운영 환경에서는 `COOKIE_SECURE=true`를 유지해 Secure 쿠키를 사용한다. 로컬 HTTP 개발에서만 `COOKIE_SECURE=false`를 설정한다.

## 필요한 환경 변수

다음 값을 서버 환경에 등록한다. 실제 값은 저장소나 소스 코드에 절대 기록하지 않는다.

| 변수 | 값 |
|---|---|
| `KAKAO_REST_API_KEY` | Kakao Developers의 REST API 키 |
| `KAKAO_CLIENT_SECRET` | 해당 REST API 키의 Client Secret |
| `KAKAO_REDIRECT_URI` | 등록한 OAuth Redirect URI와 정확히 일치하는 값 |
| `APP_SESSION_SECRET` | 최소 32바이트 이상의 무작위 비밀값 |
| `COOKIE_SECURE` | 운영 `true`, 로컬 HTTP 개발 `false` |

`APP_SESSION_SECRET` 생성 예시(개발자 로컬 터미널에서 실행):

```sh
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

GitHub Actions 배포 시에는 GitHub repository Settings → Secrets and variables → Actions → New repository secret에 등록한다. 배포 플랫폼에도 동일한 환경 변수를 별도로 등록해야 한다. 값은 이슈·PR·채팅·커밋에 붙여 넣지 않는다.

## API

- `GET /api/v1/auth/kakao/login`: Kakao 로그인 시작
- `GET /api/v1/auth/kakao/callback`: OAuth 콜백
- `GET /api/v1/auth/me`: 현재 로컬 계정 식별자 확인(쿠키 인증 필요)
- `POST /api/v1/auth/logout`: 로컬 세션 쿠키 삭제

## 아직 완료되지 않은 연결

- `GameSession`을 인증 계정에 선택·생성하고, 해당 계정의 SQLite 저장소 namespace에 연결하는 HTTP 런타임 계층은 별도 작업이다.
- 계정 세션의 영속적 폐기/강제 로그아웃 및 다중 기기 세션 관리 UI는 아직 구현하지 않았다.
- 외부 서비스 배포와 실제 카카오 계정으로 하는 end-to-end 검증은 환경 변수와 배포 주소가 준비된 뒤 수행한다.
- 이 로그인 구현만으로 게임이 플레이 가능한 상태가 되지는 않는다.


## 계정 런타임 연결 준비 (2026-12-12)

- `AccountSessionRegistry` 서비스 기반을 추가했다. 검증된 카카오 앱 범위 계정 ID를 키로 GameSession을 생성·재사용하고, 서로 다른 계정은 서로 다른 세션 인스턴스를 사용한다.
- 레지스트리 단위 테스트는 동일 계정 재사용, 계정 간 분리, 비카카오/위조 계정 ID 거부를 확인한다.
- 기존 공개 API 경계 테스트는 플레이어/세션 API 경로를 현 단계에서 공개하지 않도록 명시하고 있다. 따라서 이번 변경에서는 HTTP 플레이어/세션 엔드포인트를 추가하지 않고 서비스 기반만 마련했다.
- 인증된 요청 처리에 레지스트리를 실제 연결하고 플레이어 읽기 모델 및 행동 API를 노출하는 작업은 기존 공개 API 경계와 통합 계약을 함께 충족할 때 진행한다.
- 외부 검증기가 연결되지 않았으므로 미검증 SQLite 저장본을 자동 활성화하지 않는다. 프로세스 재시작 및 기기 간 진행도 연속성은 아직 완료되지 않았다.

## 인증 계정 런타임 의존성 연결 (2026-12-12)

- `get_authenticated_game_session`을 FastAPI 내부 의존성으로 추가했다. 요청의 서명된 HttpOnly 세션 쿠키를 검증한 뒤에만 Kakao app-scoped account ID로 `AccountSessionRegistry`에서 세션을 선택한다.
- 인증 쿠키가 없거나 서명이 유효하지 않으면 401로 차단하고, 인증 설정이 누락되면 503으로 차단한다.
- 동일 계정은 같은 프로세스에서 동일 `GameSession`을 재사용하며, 서로 다른 계정은 서로 다른 세션을 받는다.
- 인증 의존성은 내부 연결 지점만 제공한다. 기존 공개 API 경계 테스트를 보존하기 위해 플레이어/세션 HTTP 경로는 추가하지 않았다.
- 레지스트리는 아직 프로세스 메모리 기반이다. SQLite 저장본 연결, 외부 검증, 검증된 저장본 복원은 미완료이며 재시작 후 이어하기를 지원한다고 주장하지 않는다.
- 새 회귀 테스트는 인증 누락 차단과 계정별 세션 재사용/격리를 검증한다. GitHub Actions 전체 테스트 run `48960695358`에서 724개 통과, 실패 0개, 경고 1개(Starlette/httpx TestClient deprecation)를 확인했다.

## 인증 플레이어 읽기 API 연결 (2026-12-12)

- `GET /api/v1/player/view`를 추가했다. 서버가 서명된 카카오 세션 쿠키를 검증하고 해당 계정의 `GameSession`만 조회한다.
- 응답은 기존 `GameSession.read_player_view()`의 공개용 투영을 사용하므로 플레이어에게 공개할 수 없는 NPC 내부 정보·미확인 정보는 기존 투영 규칙을 따른다.
- 인증되지 않은 요청은 401, 아직 캐릭터가 생성되지 않은 계정은 409를 반환한다. 계정 간 세션 분리는 별도 회귀 테스트로 확인한다.
- 플레이어 읽기 경로는 인증을 요구하는 제한된 경로로만 공개했다. 세션 원본 상태나 임의 GameState를 반환하는 API는 만들지 않았다.
- 캐릭터 생성·초기 캠페인 생성, 세션 행동 API, SQLite 자동 커밋 및 검증 저장본 복원은 여전히 별도 미완료다.

## 카카오 인증 UI 연결 (2026-12-12)

- 상단 UI에 카카오 로그인/로그아웃 버튼과 계정 상태를 추가했다.
- 로그인 버튼은 OAuth 시작 경로로 이동하고, 화면 진입 시 `/api/v1/auth/me`로 세션을 확인한다.
- 인증된 계정은 `/api/v1/player/view` 조회를 시도한다. 캐릭터가 아직 없는 경우 409를 정상적인 '캐릭터 생성 대기' 상태로 처리한다.
- 브라우저는 same-origin HttpOnly 세션 쿠키만 사용하며 카카오 액세스 토큰을 저장하거나 읽지 않는다.
- 전체 CI에서 758개 테스트 통과를 확인했다(run `48961473906`, 코드 커밋 `ea8b84ca18ab318227144e90f29d03f5a90f0993`).

## 플레이어 데이터 UI 연결 (2026-12-12)

- 인증 성공 후 `/api/v1/player/view`의 안전한 플레이어 읽기 모델을 받아 지원되는 게임 메뉴에 표시한다.
- 서버 read model에 없는 항목은 UI가 임의 생성하지 않고 아직 연결되지 않았다고 표시한다.
- 캐릭터가 생성되지 않은 계정은 409 응답을 받아 캠페인 준비 화면을 유지한다.
- CI run `48961640793`: 759 passed, 0 failed, 1 deprecation warning.


## 계정별 SQLite 저장·검증 복원 연동 (2026-12-12)

- 계정별 GameSession 행동과 canonical world clock 전이는 SQLite append-only SaveRecord로 자동 저장한다.
- 외부 검증 통과 저장본의 재시작 후 자동 활성화와 정확한 저장본 활성화 API, 새 rollback ledger를 생성하는 롤백 API를 연결했다.
- 정본 규칙 해시는 7개 원본 설정집 및 승인 추가 명세에서 자동 계산한다. 검증기 버전 설정이 없거나 검증 결과가 미검증이면 세션 복원을 차단한다.
- 외부 검증기 자체 연결과 실제 카카오 OAuth·무료 호스팅 배포 end-to-end는 미완료다.
