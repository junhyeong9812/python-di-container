# 설계 문서: 미니 DI 컨테이너 (Python `inspect` 기반)

> `notes.md`에 정리한 inspect/DI 동작 원리를 바탕으로, 학습 목적의 작은 DI 컨테이너를 직접 구현하기 위한 설계 문서.

---

## 1. 요구사항

### 1.1 기능 요구사항

- **`@injectable` 데코레이터**로 클래스를 컨테이너에 등록한다.
- 등록된 클래스의 **`__init__` 시그니처를 `inspect`로 읽어** 의존성을 자동 주입한다.
- 의존성은 **타입 힌트(`param.annotation`)**를 키로 해석한다.
- **싱글톤 / 프로토타입 두 가지 스코프**를 지원한다.
  - `singleton`: 컨테이너에 1개만 존재. 재요청 시 같은 참조 반환.
  - `prototype`: 매 요청마다 새 인스턴스 생성.
- **순환 의존성을 검출**해 명확한 에러로 알린다.
- **위상 정렬(topological sort)**로 인스턴스 생성 순서를 결정한다.
- **패키지 자동 스캔**: `importlib` + `pkgutil`로 지정된 패키지를 재귀적으로 임포트해, 데코레이터가 자동 실행되도록 한다.
- **부트스트랩 진입점**: `bootstrap(package_name)` 한 번 호출로 스캔 → 그래프 분석 → 컨테이너 반환.

### 1.2 비기능 요구사항

- 외부 의존성 0개 (Python 3.10+ 표준 라이브러리만 사용).
- 학습용이므로 **코드의 명확성 > 성능**.
- 핵심 모듈 한 개 파일이 200줄을 넘지 않도록 분할.

### 1.3 비범위 (Out of Scope)

- HTTP request/session 스코프
- `Optional[X]`, `list[X]`, `Union[X, Y]` 등 제네릭/유니온 타입 해석
- 인터페이스(추상 클래스) → 구현체 바인딩 (`@injectable(provides=Interface)`)
- 비동기 팩토리 (`async def __init__`)
- 설정 파일/환경 변수 주입
- 메서드 인젝션 (FastAPI `Depends` 스타일)

---

## 2. 제약조건

| 항목 | 제약 |
|------|------|
| 언어 | Python 3.10+ (PEP 604 `X \| Y` 문법, `typing.get_type_hints` 안정 동작) |
| 의존성 | 표준 라이브러리만 (`inspect`, `typing`, `importlib`, `pkgutil`) |
| 타입 시스템 | 모든 등록 클래스의 `__init__` 인자에 타입 힌트가 있어야 함 (없으면 에러 또는 기본값 사용) |
| 동시성 | 단일 스레드 가정 (멀티스레드 락은 비범위) |

---

## 3. 선택지 비교 (핵심 결정 지점)

### 3.1 데코레이터 스타일

| 선택지 | 형태 | 장점 | 단점 |
|--------|------|------|------|
| **A. 인자 없는 형태 + 인자 있는 형태 동시 지원 (선택)** | `@injectable` / `@injectable(scope='prototype')` | 사용자가 가장 자연스럽게 쓰는 형태 | 데코레이터 분기 코드 한 단계 추가 |
| B. 인자 필수 | `@injectable()` / `@injectable(scope='prototype')` | 구현 단순 | `@injectable()` 빈 괄호가 어색 |
| C. 클래스 데코레이터 + 별도 함수 | `injectable(scope='prototype')(cls)` | 명시적 | 사용자 코드가 길어짐 |

**선택: A** — 가장 친숙한 사용감. 분기 비용은 미미.

### 3.2 스코프 표현

| 선택지 | 형태 | 장점 | 단점 |
|--------|------|------|------|
| **A. `Scope` Enum (선택)** | `Scope.SINGLETON / Scope.PROTOTYPE` | 타입 안전, IDE 자동완성 | 임포트 한 줄 추가 |
| B. 문자열 리터럴 | `'singleton' / 'prototype'` | Spring 스타일과 친숙 | 오타 위험 |

**선택: A** — 학습 프로젝트에서도 타입 안전 기본값이 좋음. 문자열도 보조로 받아 변환 가능.

### 3.3 등록 자료구조

| 선택지 | 형태 | 장점 | 단점 |
|--------|------|------|------|
| **A. 모듈 전역 dict (선택)** | `_registry: dict[type, ComponentMeta] = {}` | 데코레이터가 임포트 시점에 바로 등록 가능 | 테스트 격리 어려움 (전역 상태) |
| B. Registry 클래스 인스턴스 | `Registry().register(cls)` | 격리 가능, 멀티 컨테이너 가능 | 데코레이터가 어떤 Registry에 등록할지 결정 필요 |

**선택: A** — 학습 목적이고 단일 부트스트랩 가정. 단, 테스트용 `Registry.clear()` 제공.

### 3.4 인스턴스 생성 시점

| 선택지 | 동작 | 장점 | 단점 |
|--------|------|------|------|
| **A. Eager (선택, 기본) + Lazy 옵션** | `bootstrap(eager=True)` 시 모든 싱글톤을 위상 순서로 즉시 생성 | 시작 시 오류 즉시 검출, 런타임 안정 | 시작 느림 |
| B. Lazy only | `resolve(cls)` 호출 시점에만 생성 | 시작 빠름 | 첫 호출 지연, 늦은 오류 |

**선택: A** — `notes.md` 4.2절 트레이드오프와 정합. Eager를 기본으로 하되 `bootstrap(..., eager=False)`로 Lazy 모드 선택 가능.

### 3.5 의존성 해결 알고리즘

| 선택지 | 동작 | 장점 | 단점 |
|--------|------|------|------|
| **A. 재귀 resolve + 스택 기반 순환 검출 (선택)** | `_resolving: set[type]`을 함께 들고 다니며 재귀 | 코드가 짧고 직관적 | Eager 시 위상 정렬을 별도로 해야 함 |
| B. 위상 정렬 후 순서대로 인스턴스화 | Kahn's algorithm 등 | 순환 검출이 자연스러움 | 코드 분량 증가 |

**선택: A + B 둘 다** — 학습 효과를 위해 위상 정렬도 구현하되, **resolve는 재귀**로 짠다. Eager bootstrap 시 위상 정렬 함수를 한 번 호출해 순환 검출 + 생성 순서를 만들고, 그 순서대로 `resolve`를 호출.

---

## 4. 결정 사항

| 항목 | 결정 |
|------|------|
| 데코레이터 | `@injectable` / `@injectable(scope=Scope.PROTOTYPE)` 둘 다 지원 |
| 스코프 | `Scope.SINGLETON` (기본), `Scope.PROTOTYPE` 두 종류 |
| 등록 자료구조 | 모듈 전역 `_registry` dict + `Registry.clear()` 헬퍼 |
| 인스턴스 생성 | Eager 기본, `bootstrap(eager=False)`로 Lazy 가능 |
| Resolve 알고리즘 | 재귀 resolve + 진입 시 위상 정렬로 순환 검출 |
| 패키지 스캔 | `importlib.import_module` + `pkgutil.walk_packages` |
| 타입 힌트 처리 | `typing.get_type_hints(cls.__init__)`로 forward reference 해결 |

---

## 5. 설계 결과

### 5.1 디렉토리 구조

```
python_di_container/
├── docs/
│   ├── design.md         ← 이 문서
│   └── notes.md          ← inspect/DI 개념 정리
├── src/
│   └── mini_di/
│       ├── __init__.py   ← 공개 API 노출
│       ├── decorators.py ← @injectable
│       ├── registry.py   ← 전역 등록소 + ComponentMeta
│       ├── scopes.py     ← Scope Enum
│       ├── container.py  ← Container 클래스 (resolve, bootstrap)
│       ├── scanner.py    ← 패키지 자동 스캔
│       └── exceptions.py ← 커스텀 예외
├── examples/
│   └── simple_app/
│       ├── __init__.py
│       ├── repositories.py  ← UserRepository
│       ├── services.py      ← UserService(repo: UserRepository)
│       └── main.py          ← bootstrap("examples.simple_app")
└── tests/
    ├── test_resolve.py
    ├── test_scope.py
    ├── test_cycle.py
    └── test_scanner.py
```

### 5.2 모듈 책임

| 모듈 | 책임 | 주요 심볼 |
|------|------|----------|
| `scopes.py` | 스코프 정의 | `class Scope(Enum)` |
| `exceptions.py` | 컨테이너 전용 예외 | `CircularDependencyError`, `NotRegisteredError`, `MissingTypeHintError` |
| `registry.py` | 클래스 → 메타데이터 매핑 보관 | `ComponentMeta`, `_registry: dict`, `register()`, `get()`, `clear()`, `all_components()` |
| `decorators.py` | `@injectable` 구현 | `injectable(cls=None, *, scope=Scope.SINGLETON)` |
| `scanner.py` | 패키지 트리 임포트 | `scan_package(package_name: str)` |
| `container.py` | resolve / 위상 정렬 / bootstrap | `Container.resolve()`, `Container.bootstrap()` |
| `__init__.py` | 공개 API 재노출 | `injectable`, `Scope`, `Container`, `bootstrap` |

### 5.3 핵심 데이터 모델

```python
# scopes.py
from enum import Enum

class Scope(Enum):
    SINGLETON = "singleton"
    PROTOTYPE = "prototype"


# registry.py
from dataclasses import dataclass

@dataclass(frozen=True)
class ComponentMeta:
    cls: type
    scope: Scope
```

### 5.4 공개 API 시그니처 (의도)

```python
# decorators.py
def injectable(cls=None, *, scope: Scope = Scope.SINGLETON):
    """클래스를 전역 registry에 등록한다.

    사용법:
        @injectable
        class A: ...

        @injectable(scope=Scope.PROTOTYPE)
        class B: ...
    """


# container.py
class Container:
    def resolve(self, cls: type) -> Any:
        """타입을 받아 인스턴스를 반환한다.

        - SINGLETON: 캐시에 있으면 재사용, 없으면 생성 후 캐시.
        - PROTOTYPE: 매번 새로 생성.
        - 미등록 타입 → NotRegisteredError.
        - 순환 의존 → CircularDependencyError.
        """

    def topological_order(self) -> list[type]:
        """등록된 모든 컴포넌트의 인스턴스화 순서를 반환한다."""


def bootstrap(package_name: str, *, eager: bool = True) -> Container:
    """패키지를 스캔하고 컨테이너를 만들어 반환한다.

    절차:
        1. scan_package(package_name) — importlib + pkgutil로 모든 모듈 임포트
        2. Container 생성
        3. topological_order() 계산 (이 단계에서 순환 의존성 검출)
        4. eager=True면 위상 순서대로 모든 SINGLETON을 즉시 인스턴스화
    """
```

### 5.5 사용 예시 (의도)

```python
# examples/simple_app/repositories.py
from mini_di import injectable

@injectable
class UserRepository:
    def find(self, user_id: int) -> dict:
        return {"id": user_id, "name": "alice"}


# examples/simple_app/services.py
from mini_di import injectable
from .repositories import UserRepository

@injectable
class UserService:
    def __init__(self, repo: UserRepository):
        self.repo = repo

    def get_user(self, user_id: int) -> dict:
        return self.repo.find(user_id)


# examples/simple_app/main.py
from mini_di import bootstrap
from .services import UserService

def main():
    container = bootstrap("examples.simple_app")
    service = container.resolve(UserService)
    print(service.get_user(1))

if __name__ == "__main__":
    main()
```

### 5.6 컴포넌트 관계도

```
┌─────────────┐
│ @injectable │ ── 임포트 시점에 호출 ──▶ ┌──────────┐
└─────────────┘                          │ Registry │ (전역 dict)
                                         └─────┬────┘
                                               │ 메타데이터 조회
                                               ▼
┌──────────┐   bootstrap(pkg)    ┌────────────────────┐
│ scanner  │ ─ importlib.walk ─▶ │     Container       │
└──────────┘                     │  - _instances cache │
                                 │  - resolve()        │
                                 │  - topological()    │
                                 └─────────┬──────────┘
                                           │ inspect.signature
                                           ▼
                                    각 클래스 __init__ 시그니처
                                           │
                                           ▼
                                    재귀 resolve / 캐싱
```

### 5.7 핵심 알고리즘 (의사코드)

#### resolve

```
def resolve(cls, _resolving=None):
    _resolving = _resolving or set()

    if cls in _resolving:                         # 1. 순환 검출
        raise CircularDependencyError

    meta = registry.get(cls)
    if meta is None:
        raise NotRegisteredError

    if meta.scope == SINGLETON and cls in cache:  # 2. 싱글톤 캐시 히트
        return cache[cls]

    _resolving.add(cls)
    hints = typing.get_type_hints(cls.__init__)   # 3. 타입 힌트 추출
    sig = inspect.signature(cls.__init__)
    kwargs = {}
    for name, param in sig.parameters.items():
        if name == 'self':
            continue
        if name not in hints:                     # 4. 타입 힌트 없음
            if param.default is Parameter.empty:
                raise MissingTypeHintError
            else:
                continue                          # 기본값 사용
        kwargs[name] = resolve(hints[name], _resolving)  # 5. 재귀
    _resolving.remove(cls)

    instance = cls(**kwargs)
    if meta.scope == SINGLETON:
        cache[cls] = instance                     # 6. 싱글톤 캐싱
    return instance
```

#### topological_order (Kahn's algorithm)

```
def topological_order():
    # 1. 의존성 그래프 구축
    deps: dict[type, set[type]] = {}
    for cls in registry.all_components():
        deps[cls] = set()
        hints = typing.get_type_hints(cls.__init__)
        for name, t in hints.items():
            if name == 'return':
                continue
            if t in registry:
                deps[cls].add(t)

    # 2. Kahn's algorithm
    in_degree = {cls: 0 for cls in deps}
    for cls, ds in deps.items():
        for d in ds:
            in_degree[cls] += 1  # cls는 d에 의존 → cls의 in-degree 증가

    queue = [cls for cls, deg in in_degree.items() if deg == 0]
    order = []
    while queue:
        cls = queue.pop(0)
        order.append(cls)
        # cls를 의존하는 노드들의 in-degree 감소
        for other, ds in deps.items():
            if cls in ds:
                in_degree[other] -= 1
                if in_degree[other] == 0:
                    queue.append(other)

    if len(order) != len(deps):
        raise CircularDependencyError(remaining=set(deps) - set(order))
    return order
```

#### scan_package

```
def scan_package(package_name):
    package = importlib.import_module(package_name)
    if not hasattr(package, '__path__'):
        return  # 단일 모듈
    for _, modname, _ in pkgutil.walk_packages(
        package.__path__,
        prefix=f"{package_name}.",
    ):
        importlib.import_module(modname)  # 임포트 → 데코레이터 자동 실행
```

---

## 6. 구현 시 주의사항

구현 모드(`orchestration-impl.md`)로 전환할 때 참고할 사항이다.

1. **`typing.get_type_hints` vs `param.annotation`**
   - `param.annotation`은 문자열로 들어올 수 있다 (`from __future__ import annotations` 또는 forward ref).
   - `typing.get_type_hints()`는 문자열을 실제 타입으로 해결해 준다.
   - **`get_type_hints`를 우선 사용**하고, fallback으로 `param.annotation`을 본다.

2. **데코레이터의 두 가지 호출 형태 분기**
   - `@injectable`: `cls`가 직접 들어옴 → `cls`를 등록하고 그대로 반환.
   - `@injectable(scope=...)`: `cls=None`으로 호출 → 클로저를 반환해야 함.
   - 첫 인자가 클래스인지 None인지로 분기.

3. **자기 자신을 의존하는 케이스**
   - `class A: def __init__(self, a: A)`: 위상 정렬에서 self-loop로 검출되어야 한다.
   - 그래프 구축 시 자기 자신은 `deps[cls].add(cls)`로 들어가므로 in-degree가 절대 0이 안 됨 → Kahn에서 자연스럽게 검출.

4. **순환 검출 메시지**
   - 단순히 "cycle"이 아니라 **어떤 사이클인지 경로를 출력**한다 (예: `A → B → C → A`).
   - resolve에서는 `_resolving`이 list가 더 유용 (순서 보존). set은 멤버십만, list로 경로 추적.
   - 절충: 멤버십 검사용 set + 경로용 list 둘 다 들고 다니거나, list만 쓰고 `cls in list`로 검사.

5. **PROTOTYPE 의존성 처리**
   - SINGLETON이 PROTOTYPE에 의존하면? PROTOTYPE은 매번 새로 생성되어야 하지만, 싱글톤이 한 번 생성될 때 받은 인스턴스를 계속 들고 있게 됨.
   - **본 미니 컨테이너에서는 이 한계를 명시**한다 (생성 시점의 PROTOTYPE 인스턴스를 유지).
   - 진짜 해결은 Provider 패턴이 필요 (`Provider[T]` 주입) — 비범위.

6. **테스트 격리**
   - 전역 `_registry`를 쓰므로, 각 테스트는 setup/teardown에서 `Registry.clear()`를 호출해야 한다.
   - pytest fixture로 자동화 (`@pytest.fixture(autouse=True)`).

7. **위상 정렬과 resolve의 역할 분리**
   - `topological_order`는 Eager bootstrap에서 **순환 검출 + 생성 순서 결정** 용도.
   - 실제 생성은 `resolve`가 한다. 위상 순서대로 `resolve(cls)`를 호출하기만 하면 되고, `resolve` 내부의 재귀는 한 단계만 들어가면 캐시에서 반환된다.

8. **공개 API 최소화**
   - `__init__.py`에서 노출할 것: `injectable`, `Scope`, `Container`, `bootstrap`, 그리고 예외 클래스들.
   - 내부 헬퍼(`_registry`, `ComponentMeta`)는 노출하지 않는다.

---

## 7. 구현 단계 제안 (구현 모드 전환 시)

| 단계 | 내용 | 검증 |
|------|------|------|
| 1 | `scopes.py`, `exceptions.py`, `registry.py` 골격 | 단위 테스트: register/get/clear |
| 2 | `decorators.py` (인자 없는 형태부터 → 인자 있는 형태) | `@injectable` 두 형태 모두 등록되는지 |
| 3 | `container.py`의 `resolve` (재귀 + 싱글톤 캐싱) | 2-depth 의존성, 싱글톤 동일 참조 |
| 4 | 순환 의존성 검출 (resolve 내부) | self-loop, A↔B 사이클 |
| 5 | `topological_order` 구현 | 위 사이클 케이스 재검증 + 정상 경로 순서 검증 |
| 6 | `scanner.py` + `bootstrap` | examples/simple_app으로 end-to-end |
| 7 | PROTOTYPE 스코프 | resolve 두 번 호출 시 다른 인스턴스 |
| 8 | README 또는 docs 보강 | 사용 예시 |

---

## 변경 이력

| 날짜 | 내용 |
|------|------|
| 2026-05-08 | 최초 작성. 코어 + 스코프 + 자동 스캔 범위로 결정. |
