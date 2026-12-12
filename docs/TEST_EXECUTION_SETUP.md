# 테스트 실행 환경

## 현재 구성

- 워크플로: `.github/workflows/tests.yml`
- 실행 방식: 수동 실행(`workflow_dispatch`) 및 작업 브랜치 `rebuild/canonical-specs-and-foundation` push 시 자동 실행
- 실행기: `ubuntu-latest` 표준 호스팅 실행기
- Python: 실행기 기본 Python 런타임 (프로젝트 요구사항은 3.11 이상)
- 의존성: `pip install -e ".[dev]"`
- 브라우저 JavaScript 구문 검사: `node --check app/static/app.js`, `node --check app/static/character-setup.js`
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
