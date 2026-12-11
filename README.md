# 무협 RPG 베타

승인된 7개 원본 설정집을 기준으로 재구축하는 무협 RPG 베타 프로젝트다.

## 원본 기준 문서

원본은 `docs/canon/`에 보존한다. 원본 문서는 수정하지 않으며 승인된 추가사항은 별도 문서로 관리한다.

## 현재 상태

현재 코드는 서비스 확인용 최소 스캐폴딩뿐이며, 게임 로직은 아직 구현되지 않았다. 외부 검증기도 연결되지 않았다.

## 로컬 실행

Python 3.11 이상:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

- 서비스 확인: `GET /`
- 프로세스 상태 확인: `GET /health`

## 테스트

```bash
pytest
```

## 개발 원칙

- 승인된 규칙만 구현한다.
- 원본에 없는 게임 규칙·수치·기능을 임의로 추가하지 않는다.
- 실제 외부 검증기 미연결 상태를 명확히 표시한다.
- 무료 도구만 사용하며 유료 서비스는 사전 승인 없이 사용하지 않는다.

진행 현황: [docs/REBUILD_STATUS.md](docs/REBUILD_STATUS.md)
구현 추적: [docs/IMPLEMENTATION_MAP.md](docs/IMPLEMENTATION_MAP.md)
