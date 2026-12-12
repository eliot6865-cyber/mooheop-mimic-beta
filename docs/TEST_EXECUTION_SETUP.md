# 테스트 실행 환경

## 현재 구성

- 워크플로: `.github/workflows/tests.yml`
- 실행 방식: 수동 실행(`workflow_dispatch`) 및 작업 브랜치 push 시 자동 실행
- 자동 push / pull request 실행은 아직 활성화하지 않음
- 실행기: `ubuntu-latest`
- Python: GitHub `ubuntu-latest` 기본 Python 런타임 (프로젝트 요구사항은 3.11 이상)
- 의존성: `pip install -e ".[dev]"`
- 테스트 명령: `python -m pytest -q`
- 권한: `contents: read`만 부여
- 작업 제한 시간: 10분
- 테스트 결과 artifact 업로드 및 캐시 사용 없음

## 비용 안전성

저장소는 비공개이므로 표준 호스팅 실행기 사용량은 저장소 소유 계정의 포함 컴퓨팅 사용량을 소비할 수 있다. 포함량을 초과한 사용은 과금될 수 있다.

현재 연결된 GitHub 권한으로는 계정의 남은 포함 사용량, 결제 예산, 초과 사용 중단 설정을 확인할 수 없다. 따라서 워크플로는 수동 실행 전용으로 두었고, 이 커밋은 테스트를 실행하지 않는다.

첫 실행 전에 GitHub 계정의 Billing / Budgets에서 Actions 및 공유 컴퓨팅 사용량의 예산을 확인하고, 가능하면 예산 한도 도달 시 사용 중단(Stop usage when budget limit is reached)을 설정해야 한다. 무료 포함 사용량 안에서만 실행할 수 있는 상태를 확인한 뒤 Actions 탭에서 Tests 워크플로를 수동 실행한다.

## 검증 상태

- 워크플로 파일 생성: 완료
- 워크플로 실행: push마다 자동 실행되며 Actions 기록에서 커밋별 결과를 확인한다.
- 2026-12-12 기준 최신 검증 커밋 `96213ee6a97a6391dd9b70c320b9724daf4fa70e`: 632 passed, 0 failed, 1 warning (Python 3.14 기본 실행기).
- 현재 워크플로는 실행기 기본 Python 런타임을 사용한다. Python 3.11 고정은 실행기 시작 오류가 발생해 적용을 보류했다.
