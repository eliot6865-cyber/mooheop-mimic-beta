# 저장소 구현 상태

## 구현 범위

`app/services/persistence.py`의 `SQLiteSaveStore`는 Python 표준 라이브러리 SQLite를 사용해 전체 `SaveRecord` 스냅샷을 계정 namespace별로 저장한다.

- `(account_id, save_id)` 복합 기본키로 계정 간 ID 공간을 분리한다.
- 저장은 `BEGIN IMMEDIATE` 트랜잭션으로 수행한다.
- 매 작업마다 연결을 열고 닫는 파일 기반 저장소이므로 `:memory:` 같은 임시 DB 경로는 명시적으로 거부한다.
- 동일 계정의 기존 save_id 덮어쓰기를 거부한다(append-only).
- parent_save_id와 rollback_save_id는 같은 account_id 안의 기존 저장본을 참조해야 한다.
- load는 전체 SaveRecord를 복원해 반환하고, list_saves는 해당 계정의 저장본만 반환한다.
- 물품 수치 무게는 Decimal로 저장/복원되어 JSON 왕복 중에도 수치 타입이 유지된다.
- save_id는 호출자가 제공한다. 자동 발급하지 않는다.
- 검증 상태는 승인된 B방식 값으로 제한하며, 검증 통과/거부 상태에는 규칙 해시·검증기 버전·실행 ID·검증 시각이 필요하다. 롤백 완료에는 rollback_save_id가 필요하다.

## 아직 연결되지 않은 기능과 안전 경계

- account_id는 인증된 계정 식별자를 호출자가 전달해야 한다. 이 저장소 자체는 로그인·인증·권한 검증을 수행하지 않는다.
- 외부 검증기를 실행하지 않으며 validation_result를 승격하거나 조작하지 않는다.
- load는 저장 스냅샷을 반환할 뿐 현재 게임 상태로 활성화하지 않는다.
- 검증 통과가 확인되지 않은 저장본을 복원 대상으로 활성화하는 기능은 구현하지 않았다.
- 실제 롤백은 검증된 전체 저장본을 활성화하는 절차와 원자적 런타임 상태 교체가 연결되어야 하므로 보류한다.
- 파일 경로, 백업 정책, 외부 검증기 연결, 계정 인증 방식은 제품 배포 설계에서 확정해야 한다.

## 테스트

`tests/test_persistence.py`는 전체 SaveRecord 왕복, 계정별 분리, append-only, 부모/롤백 참조 무결성, 타 계정 조회 차단을 다룬다. 테스트 코드는 추가했으나 최신 전체 테스트 실행은 미확인이다.
