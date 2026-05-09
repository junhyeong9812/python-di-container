# 미니 DI 컨테이너 구현 단계별 가이드

> 따라치기 형태. 각 코드 줄의 1줄 주석은 **그 줄이 파이썬에서 어떤 역할인지**를 설명한다.
> 주석을 읽고 코드만 직접 타이핑하며 익히는 데 목적이 있다.

## 사용법

각 Phase마다:
1. **목표**를 읽는다.
2. **만들 파일** 경로를 확인한다.
3. **코드** 블록의 주석을 먼저 읽고 의미를 이해한 뒤, 코드 부분을 손으로 친다.
4. **수동 검증** 섹션의 명령으로 동작을 확인한다.

## 전체 흐름

| Phase | 내용 | 결과물 |
|-------|------|--------|
| 0 | 사전 준비 (디렉토리, pyproject.toml) | 패키지 구조 + 편집 가능 설치 |
| 1 | `scopes.py`, `exceptions.py` | 스코프 enum, 사용자 정의 예외 |
| 2 | `registry.py` | 전역 등록소 + ComponentMeta |
| 3 | `decorators.py` | `@injectable` 두 형태 지원 |
| 4 | `container.py` 1차 (싱글톤만) | 재귀 resolve + 싱글톤 캐싱 |
| 5 | 순환 의존성 검출 추가 | `_path` 추적 |
| 6 | PROTOTYPE 스코프 추가 | scope에 따른 캐싱 분기 |
| 7 | `topological_order` 추가 | Kahn's algorithm |
| 8 | `scanner.py` + `bootstrap` + 예제 + `__init__.py` | end-to-end 실행 |

---

## Phase 0 — 사전 준비

### 목표

- 프로젝트 디렉토리 구조를 만든다.
- 최소한의 `pyproject.toml`로 `mini_di` 패키지를 편집 가능 모드로 설치한다.
- 이후 모든 phase에서 `from mini_di import ...`가 어디서나 동작하게 만든다.

### 만들 파일/폴더 (mkdir + touch)

```bash
# 프로젝트 루트는 /home/jun/project/python_di_container/ 라고 가정.

mkdir -p /home/jun/project/python_di_container/src/mini_di
mkdir -p /home/jun/project/python_di_container/examples/simple_app
mkdir -p /home/jun/project/python_di_container/tests

touch /home/jun/project/python_di_container/pyproject.toml
touch /home/jun/project/python_di_container/src/mini_di/__init__.py
touch /home/jun/project/python_di_container/examples/simple_app/__init__.py
```

### 트리 (참고)

```
/home/jun/project/python_di_container/
├── pyproject.toml          ← 신규
├── src/
│   └── mini_di/
│       └── __init__.py     ← 신규 (빈 파일)
├── examples/
│   └── simple_app/
│       └── __init__.py     ← 신규 (빈 파일)
└── tests/                  ← 신규 (Phase 8까지 비어둠, 검증 스크립트 둘 곳)
```

### 코드

#### `pyproject.toml`

```toml
# 표준 PEP 621 메타데이터 섹션. 패키지 이름/버전 등 정의.
[project]
name = "mini-di"                   # 배포 이름. 임포트 이름(mini_di)과 다름에 유의.
version = "0.1.0"                  # 시멘틱 버전.
requires-python = ">=3.10"         # PEP 604 (X | None) 문법을 쓰므로 3.10 이상.
description = "Learning DI container based on inspect"

# 빌드 도구 정보. 표준화된 build-system 섹션.
[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"

# setuptools가 src/ 하위의 패키지를 자동 탐색하도록 지정.
[tool.setuptools.packages.find]
where = ["src"]
```

#### `src/mini_di/__init__.py`

```python
# 빈 파일. 폴더를 패키지로 인식시키는 역할만 한다. 공개 API는 Phase 8에서 채운다.
```

#### `examples/simple_app/__init__.py`

```python
# 빈 파일. examples.simple_app을 패키지로 인식시키기 위함.
```

### 수동 검증

```bash
# 편집 가능 모드로 설치. 코드 수정 시 재설치 불필요.
pip install -e /home/jun/project/python_di_container

# 임포트 확인. 아무 에러 없이 통과해야 한다.
python -c "import mini_di; print(mini_di)"
```

---

## Phase 1 — Scope와 예외 정의

### 목표

- 두 스코프(`SINGLETON`, `PROTOTYPE`)를 표현하는 `Scope` Enum을 만든다.
- 컨테이너가 던질 4가지 사용자 정의 예외를 만든다.

### 만들 파일 (touch)

```bash
touch /home/jun/project/python_di_container/src/mini_di/scopes.py
touch /home/jun/project/python_di_container/src/mini_di/exceptions.py
```

### 코드

#### `src/mini_di/scopes.py`

```python
from enum import Enum  # 표준 라이브러리. 열거형 정의용 베이스 클래스.


class Scope(Enum):  # Enum을 상속한 열거형 클래스. 멤버는 클래스 본문에서 클래스 변수처럼 정의한다.
    SINGLETON = "singleton"  # Enum 멤버. 클래스 변수처럼 보이지만 자동으로 Scope 인스턴스가 된다.
    PROTOTYPE = "prototype"  # Scope.PROTOTYPE.value 는 "prototype" 문자열을 돌려준다.
```

#### `src/mini_di/exceptions.py`

```python
class DIError(Exception):  # 사용자 정의 예외 베이스. 빌트인 Exception을 상속해 만든 클래스.
    pass  # 본문이 비어있을 때 쓰는 자리채움 문장(no-op).


class NotRegisteredError(DIError):  # DIError를 상속한 구체 예외. registry에 없는 타입을 resolve할 때 발생.
    pass


class CircularDependencyError(DIError):  # 순환 의존성이 검출됐을 때 발생.
    pass


class MissingTypeHintError(DIError):  # __init__ 매개변수에 타입 힌트가 없을 때 발생.
    pass
```

### 수동 검증

```bash
python -c "from mini_di.scopes import Scope; print(Scope.SINGLETON, Scope.PROTOTYPE.value)"
# 출력 예: Scope.SINGLETON prototype

python -c "from mini_di.exceptions import CircularDependencyError; raise CircularDependencyError('test')"
# 출력 예: ... CircularDependencyError: test
```

---

## Phase 2 — Registry (전역 등록소)

### 목표

- 클래스 → 메타데이터 매핑을 담을 모듈 전역 dict을 만든다.
- `ComponentMeta` 데이터 클래스로 메타데이터 형태를 고정한다.
- `register / get / all_components / clear` 4개 함수를 제공한다.

### 만들 파일 (touch)

```bash
touch /home/jun/project/python_di_container/src/mini_di/registry.py
```

### 코드

```python
from dataclasses import dataclass  # @dataclass 데코레이터. __init__/__repr__/__eq__ 자동 생성.

from .scopes import Scope  # 점 하나는 같은 패키지(mini_di) 안의 모듈을 가리키는 상대 임포트.


@dataclass(frozen=True)  # 클래스 데코레이터. frozen=True는 인스턴스 속성을 불변(immutable)으로 만든다.
class ComponentMeta:  # 데이터 보관용 클래스. dataclass가 boilerplate(__init__ 등)를 자동 생성.
    cls: type  # 인스턴스 필드. type은 "클래스 객체 자체"를 받는 타입 표시.
    scope: Scope  # Scope enum 값을 받는 필드.


_registry: dict[type, ComponentMeta] = {}  # 모듈 전역 변수. 모듈이 처음 임포트될 때 1회만 초기화된다.


def register(cls: type, scope: Scope) -> None:  # 모듈 레벨 함수. 클래스 외부에 정의된 일반 함수.
    _registry[cls] = ComponentMeta(cls=cls, scope=scope)  # dict에 키-값 할당. 같은 키면 값을 덮어쓴다.


def get(cls: type) -> ComponentMeta | None:  # 반환 타입 표기에 X | None 사용 (Python 3.10+ 문법).
    return _registry.get(cls)  # dict.get은 키가 없으면 None을 돌려준다 (KeyError가 발생하지 않는다).


def all_components() -> list[type]:  # 등록된 모든 클래스를 리스트로 반환하는 함수.
    return list(_registry.keys())  # dict.keys()는 view 객체이므로 list()로 복사해 돌려준다.


def clear() -> None:  # 테스트용. 등록 상태를 비우는 함수.
    _registry.clear()  # dict의 인스턴스 메서드. 모든 키-값을 삭제한다 (dict 자체는 유지).
```

### 수동 검증

```bash
python <<'PY'
from mini_di.registry import register, get, all_components, clear
from mini_di.scopes import Scope

class A: pass
register(A, Scope.SINGLETON)
print(get(A))                # ComponentMeta(cls=<class '__main__.A'>, scope=<Scope.SINGLETON: 'singleton'>)
print(all_components())      # [<class '__main__.A'>]
clear()
print(all_components())      # []
PY
```

---

## Phase 3 — `@injectable` 데코레이터

### 목표

- `@injectable` (인자 없음) 형태와 `@injectable(scope=Scope.PROTOTYPE)` (인자 있음) 형태를 모두 지원한다.
- 임포트 시점에 자동으로 `register`가 호출되도록 한다.

### 만들 파일 (touch)

```bash
touch /home/jun/project/python_di_container/src/mini_di/decorators.py
```

### 코드

```python
from .registry import register  # 같은 패키지의 registry 모듈에서 register 함수만 가져온다.
from .scopes import Scope  # Scope enum.


def injectable(cls=None, *, scope: Scope = Scope.SINGLETON):  # *는 그 이후를 키워드 전용 인자로 강제하는 표시.
    """클래스 데코레이터. @injectable 또는 @injectable(scope=...) 두 형태를 모두 지원한다."""

    def wrap(target_cls):  # 안쪽에 정의된 함수(클로저). 외부 변수 scope를 캡처해 사용한다.
        register(target_cls, scope)  # 전역 registry에 등록한다.
        return target_cls  # 데코레이터는 보통 변환된 객체를 돌려주지만, 여기서는 원본 클래스를 그대로 돌려준다.

    if cls is None:  # @injectable(scope=...) 형태. 데코레이터 팩토리로 호출된 경우 cls 위치는 None.
        return wrap  # 클래스를 받을 함수(wrap)를 돌려준다. 이후 데코레이터 적용 시 wrap(cls)이 호출된다.
    return wrap(cls)  # @injectable 형태. cls가 직접 들어온 경우 즉시 등록 후 클래스를 돌려준다.
```

### 수동 검증

```bash
python <<'PY'
from mini_di.decorators import injectable
from mini_di.registry import all_components, get, clear
from mini_di.scopes import Scope

clear()

@injectable
class A: pass

@injectable(scope=Scope.PROTOTYPE)
class B: pass

print(all_components())   # [A, B]
print(get(A).scope)       # Scope.SINGLETON
print(get(B).scope)       # Scope.PROTOTYPE
PY
```

---

## Phase 4 — Container 1차 (재귀 resolve + 싱글톤 캐싱)

### 목표

- `Container` 클래스를 만들고 `resolve(cls)` 메서드를 구현한다.
- 의존성은 `inspect.signature` + `typing.get_type_hints`로 읽고 재귀로 해결한다.
- 일단 **싱글톤만** 처리한다 (PROTOTYPE은 Phase 6에서 추가).
- 일단 **순환 검출 없음** (Phase 5에서 추가).

### 만들 파일 (touch)

```bash
touch /home/jun/project/python_di_container/src/mini_di/container.py
```

### 코드

```python
import inspect  # 함수/클래스 시그니처 조회용 표준 라이브러리.
import typing  # get_type_hints 사용을 위해.
from typing import Any  # "임의의 타입"을 나타내는 표시.

from .registry import get as registry_get  # as로 별칭. 인스턴스 메서드 self.get 등과 헷갈리지 않게.
from .scopes import Scope
from .exceptions import NotRegisteredError, MissingTypeHintError


class Container:  # 인스턴스 생성과 캐싱을 담당하는 클래스.

    def __init__(self) -> None:  # 더블 언더스코어 메서드. 인스턴스 생성 시 자동 호출되는 초기화자.
        self._instances: dict[type, Any] = {}  # 인스턴스 속성. self.를 통해 인스턴스에 묶인 변수.

    def resolve(self, cls: type) -> Any:  # 인스턴스 메서드. 첫 인자 self는 호출 시 자동으로 들어간다.
        meta = registry_get(cls)  # 모듈 레벨 함수 호출.
        if meta is None:  # is None은 None 비교의 권장 형태 (==보다 명시적).
            raise NotRegisteredError(f"{cls.__name__} is not registered")  # __name__은 클래스의 이름 문자열.

        if cls in self._instances:  # 캐시 히트 (Phase 4에서는 모든 등록을 싱글톤처럼 처리).
            return self._instances[cls]

        kwargs = self._resolve_kwargs(cls)  # 의존성 인자들을 dict 형태로 모은다.
        instance = cls(**kwargs)  # **는 dict를 키워드 인자로 펼친다. cls(...)는 클래스 호출 = 인스턴스 생성.

        self._instances[cls] = instance  # 캐시에 저장 (다음 요청 시 재사용).
        return instance

    def _resolve_kwargs(self, cls: type) -> dict[str, Any]:  # 언더스코어 prefix는 "내부용" 관습 표시.
        if cls.__init__ is object.__init__:  # __init__ 미정의 시 object의 것이 상속됨. 이 경우 인자 없음.
            return {}

        sig = inspect.signature(cls.__init__)  # Signature 객체를 반환. 매개변수 정보를 담는다.
        try:
            hints = typing.get_type_hints(cls.__init__)  # 문자열 annotation을 실제 타입 객체로 해석.
        except NameError:  # forward reference가 미해결일 때 발생할 수 있다.
            hints = {}

        kwargs: dict[str, Any] = {}
        for name, param in sig.parameters.items():  # 매개변수 이름과 Parameter 객체를 순서대로 순회.
            if name == "self":  # 인스턴스 메서드의 첫 인자 self. 컨테이너가 채우지 않는다.
                continue
            if name not in hints:  # 타입 힌트가 없는 매개변수.
                if param.default is inspect.Parameter.empty:  # is로 동일성 비교. Parameter.empty는 sentinel 객체.
                    raise MissingTypeHintError(
                        f"{cls.__name__}.__init__ parameter '{name}' has no type hint"
                    )
                continue  # 기본값이 있으면 컨테이너가 안 채워도 호출 시 default가 쓰인다.
            dep_type = hints[name]
            kwargs[name] = self.resolve(dep_type)  # 재귀 호출. 의존 타입을 다시 resolve.
        return kwargs
```

### 수동 검증

```bash
python <<'PY'
from mini_di.decorators import injectable
from mini_di.container import Container
from mini_di.registry import clear

clear()

@injectable
class Repo:
    def hello(self): return "repo"

@injectable
class Service:
    def __init__(self, repo: Repo):
        self.repo = repo

c = Container()
s1 = c.resolve(Service)
s2 = c.resolve(Service)
print(s1.repo.hello())   # repo
print(s1 is s2)          # True  (싱글톤 캐싱)
print(s1.repo is s2.repo)# True
PY
```

---

## Phase 5 — 순환 의존성 검출

### 목표

- 의존성 해결 중에 **현재 해결 경로**를 추적해 사이클을 검출한다.
- 사이클 발견 시 `A -> B -> C -> A` 형태로 경로를 메시지에 담는다.
- Phase 4에서 만든 `resolve`를 내부 `_resolve(cls, _path)`로 분리하고, 공개 메서드는 빈 경로로 위임한다.

### 수정 파일 (기존 파일에 변경)

```
/home/jun/project/python_di_container/src/mini_di/container.py
  - 상단에 CircularDependencyError import 추가
  - resolve / _resolve_kwargs 시그니처와 본문 변경
```

### 코드 (변경된 메서드만)

```python
# 기존 import 줄 뒤에 추가.
from .exceptions import (
    NotRegisteredError,
    MissingTypeHintError,
    CircularDependencyError,  # 새로 import.
)
```

```python
    def resolve(self, cls: type) -> Any:  # 공개 진입 메서드. 시그니처는 그대로.
        return self._resolve(cls, _path=[])  # 내부 헬퍼에 빈 경로 리스트를 넘겨 위임.

    def _resolve(self, cls: type, _path: list[type]) -> Any:  # 내부 메서드. 현재 해결 경로를 받는다.
        if cls in _path:  # 이미 해결 중인 클래스를 또 만남 → 사이클.
            cycle = _path[_path.index(cls):] + [cls]  # 사이클 시작점부터 끝까지 잘라내고 cls를 다시 붙인다.
            raise CircularDependencyError(  # 사용자 정의 예외 발생.
                " -> ".join(c.__name__ for c in cycle)  # 클래스 이름들을 화살표로 연결한 문자열.
            )

        meta = registry_get(cls)
        if meta is None:
            raise NotRegisteredError(f"{cls.__name__} is not registered")

        if cls in self._instances:  # 싱글톤 캐시 히트 (Phase 4와 동일).
            return self._instances[cls]

        kwargs = self._resolve_kwargs(cls, _path)  # _path를 함께 넘긴다.
        instance = cls(**kwargs)
        self._instances[cls] = instance
        return instance

    def _resolve_kwargs(self, cls: type, _path: list[type]) -> dict[str, Any]:  # _path 매개변수 추가.
        if cls.__init__ is object.__init__:
            return {}

        sig = inspect.signature(cls.__init__)
        try:
            hints = typing.get_type_hints(cls.__init__)
        except NameError:
            hints = {}

        kwargs: dict[str, Any] = {}
        for name, param in sig.parameters.items():
            if name == "self":
                continue
            if name not in hints:
                if param.default is inspect.Parameter.empty:
                    raise MissingTypeHintError(
                        f"{cls.__name__}.__init__ parameter '{name}' has no type hint"
                    )
                continue
            dep_type = hints[name]
            kwargs[name] = self._resolve(dep_type, _path + [cls])  # 새 list로 복사하며 cls를 끝에 추가.
        return kwargs
```

### 수동 검증

```bash
python <<'PY'
from mini_di.decorators import injectable
from mini_di.container import Container
from mini_di.exceptions import CircularDependencyError
from mini_di.registry import clear

clear()

# 사이클 케이스: A -> B -> A (forward reference 문자열로 회피)
@injectable
class A:
    def __init__(self, b: "B"): self.b = b

@injectable
class B:
    def __init__(self, a: A): self.a = a

c = Container()
try:
    c.resolve(A)
except CircularDependencyError as e:
    print("OK:", e)   # 예: A -> B -> A
PY
```

---

## Phase 6 — PROTOTYPE 스코프 추가

### 목표

- `meta.scope`에 따라 캐싱을 분기한다.
  - `SINGLETON`: 캐시 히트 시 재사용, 없으면 생성 후 캐시.
  - `PROTOTYPE`: 캐시 자체를 거치지 않고 매번 생성.
- 한계 명시: 싱글톤이 PROTOTYPE을 의존하면 첫 생성 때 받은 인스턴스를 계속 들고 있게 된다 (`design.md` 6.5).

### 수정 파일 (기존 파일에 변경)

```
/home/jun/project/python_di_container/src/mini_di/container.py
  - _resolve 메서드의 캐시 분기 2줄 변경
```

### 코드 (변경 부분만)

```python
    def _resolve(self, cls: type, _path: list[type]) -> Any:
        if cls in _path:
            cycle = _path[_path.index(cls):] + [cls]
            raise CircularDependencyError(
                " -> ".join(c.__name__ for c in cycle)
            )

        meta = registry_get(cls)
        if meta is None:
            raise NotRegisteredError(f"{cls.__name__} is not registered")

        if meta.scope == Scope.SINGLETON and cls in self._instances:  # 변경: SINGLETON일 때만 캐시 히트 검사.
            return self._instances[cls]

        kwargs = self._resolve_kwargs(cls, _path)
        instance = cls(**kwargs)

        if meta.scope == Scope.SINGLETON:  # 변경: SINGLETON일 때만 캐시에 저장. PROTOTYPE은 저장 안 함.
            self._instances[cls] = instance
        return instance
```

### 수동 검증

```bash
python <<'PY'
from mini_di.decorators import injectable
from mini_di.scopes import Scope
from mini_di.container import Container
from mini_di.registry import clear

clear()

@injectable
class Singleton: pass

@injectable(scope=Scope.PROTOTYPE)
class Prototype: pass

c = Container()
print(c.resolve(Singleton) is c.resolve(Singleton))   # True
print(c.resolve(Prototype) is c.resolve(Prototype))   # False (매번 새 인스턴스)
PY
```

---

## Phase 7 — 위상 정렬 `topological_order`

### 목표

- 등록된 모든 컴포넌트의 의존성 그래프를 만든 뒤 Kahn's algorithm으로 위상 정렬한다.
- 결과 순서대로 `resolve`를 호출하면, 캐시 덕분에 각 클래스는 한 번씩만 실제로 인스턴스화된다.
- 위상 정렬 자체로도 사이클을 검출할 수 있다 (`resolve`의 경로 추적과 별개로 부트스트랩 시점에 한 번 더 확인).

### 수정 파일 (기존 파일에 변경)

```
/home/jun/project/python_di_container/src/mini_di/container.py
  - 상단 registry import에 all_components 추가
  - topological_order, _direct_dependencies 두 메서드 추가
```

### 코드 (추가 부분)

```python
# 기존 from .registry import get as registry_get 줄을 다음으로 교체.
from .registry import get as registry_get, all_components  # all_components 추가 import.
```

```python
    def topological_order(self) -> list[type]:  # 인스턴스 메서드. 의존성 그래프 위상 순서를 반환.
        deps: dict[type, set[type]] = {}  # 클래스 → 그 클래스가 의존하는 클래스들의 set.
        for cls in all_components():  # 등록된 모든 클래스를 순회.
            deps[cls] = self._direct_dependencies(cls)  # 직접 의존성을 계산.

        in_degree: dict[type, int] = {cls: 0 for cls in deps}  # dict comprehension. 각 클래스의 진입 차수 초기화.
        for cls, ds in deps.items():  # 그래프 순회.
            for d in ds:  # cls는 d에 의존 → 의존성이 채워진 다음에야 cls를 만들 수 있음.
                if d in in_degree:  # 등록된 클래스들 사이의 엣지만 카운트. 외부 타입은 무시.
                    in_degree[cls] += 1  # cls의 진입 차수 +1.

        queue = [cls for cls, deg in in_degree.items() if deg == 0]  # list comprehension. 진입 차수 0인 노드.
        order: list[type] = []
        while queue:  # while 루프. queue가 비면 종료.
            cls = queue.pop(0)  # 리스트 앞쪽에서 꺼냄. (간단한 큐, 학습용으로는 충분.)
            order.append(cls)
            for other, ds in deps.items():  # cls를 의존하는 다른 노드들의 진입 차수를 감소시킨다.
                if cls in ds and other not in order and other not in queue:
                    in_degree[other] -= 1
                    if in_degree[other] == 0:
                        queue.append(other)

        if len(order) != len(deps):  # 모든 노드를 처리하지 못했다 → 사이클 존재.
            remaining = set(deps) - set(order)
            raise CircularDependencyError(
                "cycle among: " + ", ".join(c.__name__ for c in remaining)
            )
        return order

    def _direct_dependencies(self, cls: type) -> set[type]:  # 한 클래스의 직접 의존성 집합을 반환.
        if cls.__init__ is object.__init__:  # __init__ 미정의 → 의존성 없음.
            return set()
        try:
            hints = typing.get_type_hints(cls.__init__)
        except NameError:
            return set()
        # set comprehension. return 키는 반환 타입 힌트라 제외, 실제 클래스 객체만 모은다.
        return {t for name, t in hints.items() if name != "return" and isinstance(t, type)}
```

### 수동 검증

```bash
python <<'PY'
from mini_di.decorators import injectable
from mini_di.container import Container
from mini_di.registry import clear

clear()

@injectable
class A: pass

@injectable
class B:
    def __init__(self, a: A): self.a = a

@injectable
class C:
    def __init__(self, a: A, b: B): self.a, self.b = a, b

c = Container()
order = c.topological_order()
print([cls.__name__ for cls in order])   # ['A', 'B', 'C'] 또는 동등한 순서
PY
```

---

## Phase 8 — 스캐너 + bootstrap + 예제 + 공개 API

### 목표

- 패키지를 통째로 임포트해 데코레이터를 자동 실행시키는 `scan_package`를 만든다.
- 스캔 + 컨테이너 생성 + (Eager 시) 전체 인스턴스화를 묶는 `bootstrap` 함수를 만든다.
- 공개 API를 `mini_di/__init__.py`로 노출한다.
- 예제 앱 `examples/simple_app/`을 만들고 실제로 실행해 본다.

### 만들/수정 파일 (touch + 덮어쓰기)

```bash
# 신규 파일
touch /home/jun/project/python_di_container/src/mini_di/scanner.py
touch /home/jun/project/python_di_container/examples/simple_app/repositories.py
touch /home/jun/project/python_di_container/examples/simple_app/services.py
touch /home/jun/project/python_di_container/examples/simple_app/main.py
```

```
# 기존 파일 덮어쓰기/수정
/home/jun/project/python_di_container/src/mini_di/__init__.py   ← Phase 0 빈 파일을 공개 API로 채움
/home/jun/project/python_di_container/src/mini_di/container.py  ← 끝부분에 bootstrap 함수 추가
```

### 코드

#### `src/mini_di/scanner.py`

```python
import importlib  # 모듈을 동적으로(문자열 이름으로) 임포트하기 위한 표준 라이브러리.
import pkgutil  # 패키지 안의 모든 모듈을 순회하기 위한 도구.


def scan_package(package_name: str) -> None:  # 모듈 레벨 함수. 패키지명을 문자열로 받는다.
    package = importlib.import_module(package_name)  # 문자열 이름으로 모듈 객체를 얻는다.
    if not hasattr(package, "__path__"):  # __path__ 속성이 있어야 패키지(폴더). 없으면 단일 모듈이라 더 순회할 게 없음.
        return
    for _, modname, _ in pkgutil.walk_packages(  # 튜플 언패킹. 첫째(finder)와 셋째(ispkg)는 안 쓰므로 _.
        package.__path__,  # 패키지 경로 리스트.
        prefix=f"{package_name}.",  # f-string. 자식 모듈 이름에 붙일 prefix.
    ):
        importlib.import_module(modname)  # 각 하위 모듈을 임포트 → 데코레이터가 실행되어 registry에 등록된다.
```

#### `src/mini_di/container.py` 끝에 추가

```python
def bootstrap(package_name: str, *, eager: bool = True) -> Container:  # 모듈 레벨 함수. *는 키워드 전용 인자 강제.
    from .scanner import scan_package  # 함수 안 import. container ↔ scanner 간 순환 임포트 방지 차원.

    scan_package(package_name)  # 패키지 트리 임포트 → @injectable 자동 실행 → registry 채워짐.
    container = Container()  # 컨테이너 인스턴스 생성.
    order = container.topological_order()  # 인스턴스화 순서 결정. 이 단계에서 사이클이 검출된다.
    if eager:
        for cls in order:  # 순서대로 모든 SINGLETON을 즉시 생성한다.
            meta = registry_get(cls)
            if meta is not None and meta.scope == Scope.SINGLETON:  # PROTOTYPE은 매번 생성이라 eager가 의미 없다.
                container.resolve(cls)
    return container
```

#### `src/mini_di/__init__.py` (덮어쓰기)

```python
from .scopes import Scope  # 공개 API: Scope enum.
from .decorators import injectable  # 공개 API: @injectable.
from .container import Container, bootstrap  # 공개 API: Container, bootstrap.
from .exceptions import (  # 공개 API: 사용자 정의 예외들.
    DIError,
    NotRegisteredError,
    CircularDependencyError,
    MissingTypeHintError,
)

__all__ = [  # 와일드카드 임포트(from x import *)에 노출할 이름 목록. 명시적 공개 API 선언.
    "Scope",
    "injectable",
    "Container",
    "bootstrap",
    "DIError",
    "NotRegisteredError",
    "CircularDependencyError",
    "MissingTypeHintError",
]
```

#### `examples/simple_app/repositories.py`

```python
from mini_di import injectable  # 패키지 mini_di의 공개 API에서 injectable을 가져온다.


@injectable  # 클래스 데코레이터. 모듈 임포트 시점에 실행되어 registry에 등록된다.
class UserRepository:  # 의존성 없는 일반 클래스.

    def find(self, user_id: int) -> dict:  # 인스턴스 메서드.
        return {"id": user_id, "name": "alice"}  # dict 리터럴.
```

#### `examples/simple_app/services.py`

```python
from mini_di import injectable
from .repositories import UserRepository  # 같은 패키지 안의 repositories 모듈에서 클래스를 가져온다.


@injectable
class UserService:

    def __init__(self, repo: UserRepository) -> None:  # __init__ 매개변수의 타입 힌트를 컨테이너가 보고 주입한다.
        self.repo = repo  # 인스턴스 속성으로 저장.

    def get_user(self, user_id: int) -> dict:  # 일반 인스턴스 메서드.
        return self.repo.find(user_id)
```

#### `examples/simple_app/main.py`

```python
from mini_di import bootstrap  # 부트스트랩 진입점.
from .services import UserService  # 상대 임포트. -m으로 실행해야 정상 동작.


def main() -> None:  # 모듈 레벨 함수.
    container = bootstrap("examples.simple_app")  # 패키지를 스캔하고 컨테이너를 반환.
    service = container.resolve(UserService)  # 타입 키로 인스턴스를 요청.
    print(service.get_user(1))  # 출력: {'id': 1, 'name': 'alice'}


if __name__ == "__main__":  # 모듈이 스크립트로 실행됐을 때만 True. 다른 모듈에서 import되면 False.
    main()
```

### 수동 검증

```bash
# 프로젝트 루트로 이동 후 실행. -m 플래그로 모듈로 실행해야 examples.simple_app 상대 임포트가 동작한다.
cd /home/jun/project/python_di_container
python -m examples.simple_app.main
# 출력: {'id': 1, 'name': 'alice'}
```

---

## 부록 A — 최종 디렉토리 구조

```
python_di_container/
├── docs/
│   ├── design.md
│   ├── notes.md
│   └── phases.md
├── pyproject.toml
├── src/
│   └── mini_di/
│       ├── __init__.py        ← 공개 API 재노출
│       ├── scopes.py
│       ├── exceptions.py
│       ├── registry.py
│       ├── decorators.py
│       ├── scanner.py
│       └── container.py
├── examples/
│   └── simple_app/
│       ├── __init__.py
│       ├── repositories.py
│       ├── services.py
│       └── main.py
└── tests/
    └── (선택적: 검증 스크립트 둘 곳)
```

---

## 부록 B — 추가 검증 시나리오

직접 다양한 케이스를 만들어 보면 동작 이해가 빠르다.

### B.1 미등록 타입 resolve

```python
from mini_di import Container, NotRegisteredError
from mini_di.registry import clear
clear()
class NotRegistered: pass
try: Container().resolve(NotRegistered)
except NotRegisteredError as e: print("OK:", e)
```

### B.2 타입 힌트 없는 매개변수

```python
from mini_di import injectable, Container, MissingTypeHintError
from mini_di.registry import clear
clear()

@injectable
class Bad:
    def __init__(self, x):  # 타입 힌트 없음
        self.x = x

try: Container().resolve(Bad)
except MissingTypeHintError as e: print("OK:", e)
```

### B.3 자기 자신을 의존 (self-loop)

```python
from mini_di import injectable, Container, CircularDependencyError
from mini_di.registry import clear
clear()

@injectable
class Self:
    def __init__(self, me: "Self"): self.me = me

try: Container().resolve(Self)
except CircularDependencyError as e: print("OK:", e)   # Self -> Self
```

### B.4 Eager bootstrap이 시작 시 사이클을 잡는지

```python
# examples/cycle_app/__init__.py 생성 후 a.py, b.py에 서로를 의존하는 클래스 정의.
# 그 후:
from mini_di import bootstrap, CircularDependencyError
try: bootstrap("examples.cycle_app")
except CircularDependencyError as e: print("OK:", e)
```

---

## 부록 C — 다음 단계 (확장 아이디어)

`design.md` 1.3 비범위 항목을 직접 구현해 보면 학습이 깊어진다.

- **인터페이스 바인딩**: `@injectable(provides=Repository)`로 추상 클래스에 구체 클래스를 매핑.
- **Provider 패턴**: SINGLETON이 PROTOTYPE을 매번 새로 받게 하기 위한 `Provider[T]` 주입.
- **`Optional[X]` 지원**: `typing.get_origin / get_args`로 Union을 풀어, None을 default로 처리.
- **request 스코프**: 컨텍스트 매니저로 진입/이탈을 표시하고 그 안에서만 캐시.

---

## 변경 이력

| 날짜 | 내용 |
|------|------|
| 2026-05-08 | 최초 작성. Phase 0~8 정리. |
