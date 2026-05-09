# 진행 기록

> 미니 DI 컨테이너 프로젝트의 단계별 진행 기록.

## 타임라인

### 1. 시작점 (2026-05-08 입력)

- 사용자 보유 자료: `python-inspect-and-di.md` (inspect 모듈 개요 + DI 컨테이너 동작 원리 정리).
- 요청: 이 자료를 바탕으로 미니 DI 컨테이너를 만드는 학습 프로젝트로 확장.
- 모드: 토론/설계 모드.

### 2. 범위 결정

사용자 선택 결과:
- **기능 범위**: 코어 + 스코프 + 자동 스캔 (가장 확장된 옵션)
- **산출물 형태**: `docs/design.md` (설계) + `docs/notes.md` (개념 정리, 기존 자료 이동)

### 3. 설계 문서화 (`docs/design.md`)

`orchestration-discuss.md` 2.3절 템플릿을 따라 작성. 핵심 결정:

| 항목 | 결정 |
|------|------|
| 데코레이터 | `@injectable` / `@injectable(scope=Scope.PROTOTYPE)` 두 형태 모두 지원 |
| 스코프 | `Scope.SINGLETON` (기본), `Scope.PROTOTYPE` |
| 등록 자료구조 | 모듈 전역 `_registry` dict + `clear()` 헬퍼 |
| 인스턴스 생성 시점 | Eager 기본, `bootstrap(eager=False)`로 Lazy 가능 |
| Resolve 알고리즘 | 재귀 + 진입 시 위상 정렬로 순환 검출 |
| 패키지 스캔 | `importlib.import_module` + `pkgutil.walk_packages` |
| 타입 힌트 처리 | `typing.get_type_hints`로 forward reference 해결 |

비범위 명시: HTTP request/session 스코프, `Optional/Union/list[X]` 등 제네릭, 인터페이스 바인딩, 비동기 팩토리, 설정 주입, 메서드 인젝션.

### 4. 단계별 가이드 작성 (`docs/phases.md`)

목표: 사용자가 따라치며 익히도록, 각 함수/메서드에 1줄 주석으로 "파이썬에서 어떤 역할인지" 설명을 붙임.

총 9단계 (Phase 0~8):
- Phase 0 — 사전 준비 (디렉토리 + `pyproject.toml`)
- Phase 1 — `scopes.py`, `exceptions.py`
- Phase 2 — `registry.py`
- Phase 3 — `decorators.py` (`@injectable` 두 형태)
- Phase 4 — `Container` 1차 (재귀 resolve + 싱글톤 캐싱)
- Phase 5 — 순환 의존성 검출 (`_path` 추적)
- Phase 6 — PROTOTYPE 스코프 (캐싱 분기)
- Phase 7 — `topological_order` (Kahn's algorithm)
- Phase 8 — `scanner.py` + `bootstrap` + 예제 + `__init__.py`

각 phase에 절대 경로 `mkdir`/`touch` 명령을 추가해, 셸에서 그대로 복사 실행 가능하게 정리.

### 5. 실제 빌드 + 런타임 검증

설계가 실제로 동작하는지 확인하기 위해 모든 파일을 실제로 생성하고 end-to-end로 실행했다.

- `pip install -e /home/jun/project/python_di_container` — 빌드/설치 통과.
- `python -m examples.simple_app.main` — 출력 `{'id': 1, 'name': 'alice'}` 정상.
- `tests/verify.py`로 11개 시나리오 전부 통과:
  - 싱글톤 캐싱 / PROTOTYPE 매번 새 인스턴스
  - `A -> B -> A` resolve 사이클 검출
  - `Selfie -> Selfie` self-loop 검출
  - `topological_order` 사이클 검출
  - 정상 위상 순서 (L1 → L2 → L3)
  - `NotRegisteredError` / `MissingTypeHintError`
  - 타입 힌트 없지만 기본값 있는 인자는 default 적용
  - `bootstrap()` end-to-end
  - eager bootstrap이 싱글톤을 정확히 1회만 인스턴스화

### 6. 발견한 이슈와 해결

| # | 이슈 | 원인 | 해결 |
|---|------|------|------|
| 1 | `python tests/verify.py` 직접 실행 시 `examples` 임포트 실패 | `python <script>`는 스크립트 디렉토리(`tests/`)만 sys.path에 추가, 프로젝트 루트는 추가 안 됨 | verify 스크립트 상단에 `sys.path.insert(0, project_root)` 추가. mini_di 자체 버그 아님. `phases.md`는 `python -m examples.simple_app.main` 형태로 안내하므로 본문 수정 불필요 |

### 7. 정리 (cleanup)

검증 완료 후 `docs/` 외 모든 산출물 삭제:
- `pip uninstall -y mini-di`
- `rm -rf src/ examples/ tests/ pyproject.toml`
- `__pycache__`, `mini_di.egg-info` 함께 제거
- 확인: `python -c "import mini_di"` → `ModuleNotFoundError` (환경 복원 완료)

---

## 최종 상태

```
/home/jun/project/python_di_container/
└── docs/
    ├── design.md     ← 설계 결정 (요구/제약/구조/API)
    ├── notes.md      ← inspect/DI 개념 정리
    ├── phases.md     ← Phase 0~8 따라치기 가이드
    └── progress.md   ← 이 문서
```

## 사용자가 다음에 할 일

1. `docs/phases.md`를 위에서부터 차례로 따라간다.
2. 각 phase의 `mkdir`/`touch` 명령으로 폴더와 파일을 만든다.
3. 코드 블록의 1줄 주석을 읽고, 코드 부분을 직접 타이핑한다.
4. 각 phase 끝의 "수동 검증" 명령으로 동작을 확인한다.
5. Phase 8까지 끝나면 `python -m examples.simple_app.main`으로 end-to-end 실행.

문서 그대로 따라가면 동작이 보장된 상태로 마무리됨 (5절에서 검증 완료).

---

## 참고 - 검증된 최종 코드 트리

빌드/검증 시점에 실제로 만들었다 지운 파일들의 위치 (`phases.md`와 동일 구조).

```
/home/jun/project/python_di_container/
├── pyproject.toml
├── src/
│   └── mini_di/
│       ├── __init__.py
│       ├── scopes.py
│       ├── exceptions.py
│       ├── registry.py
│       ├── decorators.py
│       ├── scanner.py
│       └── container.py
└── examples/
    └── simple_app/
        ├── __init__.py
        ├── repositories.py
        ├── services.py
        └── main.py
```
