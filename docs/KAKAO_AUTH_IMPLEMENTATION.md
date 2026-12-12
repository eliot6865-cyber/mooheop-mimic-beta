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


## 인증 계정 런타임 연결 (2026-12-12)

- `AccountSessionRegistry`는 검증된 카카오 앱 범위 계정 ID를 키로 하나의 `GameSession`을 생성·재사용한다. 클라이언트가 임의의 account_id를 전달해 다른 계정 세션을 선택하는 입력 경로는 제공하지 않는다.
- `GET /api/v1/game/session`은 로그인 쿠키의 계정에 연결된 세션 상태를 반환한다.
- `GET /api/v1/player/view`는 같은 인증 경계로 해당 세션의 플레이어 읽기 모델만 반환하며, 캐릭터 미생성 상태는 HTTP 409로 명시한다.
- 서로 다른 카카오 계정은 서로 다른 GameSession 인스턴스를 사용한다. 동일 계정은 동일 서버 프로세스 안에서 같은 세션을 재사용한다.
- **중요한 제한:** 현재 레지스트리는 프로세스 메모리 기반이다. 외부 저장 검증기가 연결되지 않았으므로 재시작 후 미검증 SQLite 저장본을 자동 활성화하지 않는다. 따라서 이 단계에서 기기 간/재시작 간 저장 진행도 연속성이 완성됐다고 간주하지 않는다.
- 다음 영속화 단계는 외부 검증 통과 저장본의 복원 정책 및 배포 환경의 영속 DB 경로가 확인된 뒤 진행한다. 검증 게이트를 우회해 미검증 저장본을 활성화하지 않는다.
- 테스트는 계정 분리·동일 계정 세션 재사용·위조 계정 ID 거부·인증 없는 접근 차단·캐릭터 미생성 읽기 응답을 포함한다.
