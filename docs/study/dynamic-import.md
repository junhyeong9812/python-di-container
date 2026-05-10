# 동적 임포트와 패키지 순회 — `importlib` + `pkgutil`

> di_container의 `scan_package`가 `@injectable` 데코레이터를 자동 실행시키는 핵심 메커니즘.
> "지정된 패키지 트리를 통째로 임포트하면 데코레이터 부수효과로 등록이 일어난다"는 패턴.

---

## 1. 문제 정의

```python
@injectable
class UserRepository: ...
```

`@injectable`은 **모듈이 임포트되는 순간** 실행되어 registry에 등록한다. 그런데 사용자가 `UserRepository`를 직접 임포트하지 않으면 registry에 들어가지 않는다.

해결: **부트스트랩 시점에 패키지를 통째로 임포트**해서 모든 모듈의 데코레이터를 실행시키자. 그게 `scan_package`.

---

## 2. di_container의 `scan_package`

```python
import importlib
import pkgutil


def scan_package(package_name: str) -> None:
    package = importlib.import_module(package_name)
    if not hasattr(package, "__path__"):
        return
    for _, modname, _ in pkgutil.walk_packages(
        package.__path__,
        prefix=f"{package_name}.",
    ):
        importlib.import_module(modname)
```

흐름:
1. `importlib.import_module(package_name)`로 최상위 패키지를 먼저 임포트.
2. 패키지 객체에 `__path__`가 있는지 확인 (없으면 단일 모듈, 더 순회 불필요).
3. `pkgutil.walk_packages`로 패키지 트리를 재귀적으로 순회.
4. 각 하위 모듈을 `importlib.import_module(modname)`로 임포트 → 거기 적힌 `@injectable`이 실행됨.

---

## 3. `importlib.import_module` 상세

### 3.1 기본 사용

```python
import importlib

mod = importlib.import_module("examples.simple_app.repositories")
print(mod.UserRepository)        # 클래스 객체
```

문자열 이름을 모듈 객체로 변환. **`import` 문과 정확히 동일**한 동작 (실제로 import 문 내부에서 같은 코드가 호출된다).

### 3.2 캐싱

```python
import sys

mod1 = importlib.import_module("os")
mod2 = importlib.import_module("os")
print(mod1 is mod2)              # True
print(sys.modules['os'] is mod1) # True
```

이미 임포트된 모듈은 **`sys.modules` 캐시**에서 즉시 반환. 두 번 임포트해도 부수효과(데코레이터)는 한 번만 실행.

### 3.3 상대 임포트

```python
mod = importlib.import_module(".sibling", package="my_pkg")
# from my_pkg import sibling 과 동등
```

점으로 시작하는 이름은 `package` 인자가 필수.

---

## 4. `pkgutil.walk_packages` 상세

### 4.1 시그니처

```python
pkgutil.walk_packages(path=None, prefix='', onerror=None)
```

- `path`: 검색할 디렉토리 리스트 (보통 `package.__path__`)
- `prefix`: 산출 모듈 이름 앞에 붙일 접두사
- `onerror`: 에러 시 호출되는 콜백

### 4.2 산출 형식

```python
for finder, modname, ispkg in pkgutil.walk_packages(...):
    print(finder, modname, ispkg)
```

- `finder`: 모듈을 찾은 finder 객체 (보통 무시)
- `modname`: 정규 이름 (`prefix` 포함)
- `ispkg`: 패키지인지(폴더+`__init__.py`) 여부

### 4.3 재귀 동작

```
my_pkg/
├── __init__.py
├── a.py
└── sub/
    ├── __init__.py
    └── b.py
```

```python
for _, name, _ in pkgutil.walk_packages(my_pkg.__path__, prefix="my_pkg."):
    print(name)
# my_pkg.a
# my_pkg.sub
# my_pkg.sub.b
```

서브 패키지를 자동으로 들어가서 모든 모듈을 산출.

### 4.4 `walk_packages` vs `iter_modules`

```python
# iter_modules — 한 디렉토리만, 재귀 안 함
for _, name, _ in pkgutil.iter_modules(path):
    ...

# walk_packages — 재귀
for _, name, _ in pkgutil.walk_packages(path):
    ...
```

DI 컨테이너는 패키지 트리 전체를 훑어야 하므로 `walk_packages`.

---

## 5. 데코레이터 부수효과로 등록되는 흐름

```
scan_package("my_app")
  ↓
import_module("my_app")            # __init__.py 실행 (등록 데코레이터 실행)
  ↓
walk_packages(my_app.__path__)
  ↓
  ├── import_module("my_app.users")       # @injectable class UserRepo 실행 → 등록
  ├── import_module("my_app.orders")      # @injectable class OrderRepo 실행 → 등록
  └── import_module("my_app.services")    # @injectable class UserService 실행 → 등록
                                          # (UserRepo가 이미 등록돼 있어야 의존성 해결됨)
```

핵심 통찰: **임포트는 부수효과를 일으킨다**. `@injectable`이 모듈 본문에서 평가되므로, 임포트만 하면 등록이 자동.

---

## 6. CPython 내부 동작

### 6.1 import 시스템 3단계

CPython의 import 시스템(소스: `Lib/importlib/_bootstrap.py`)은 다음 3단계로 작동:

1. **Finder (탐색자)**: "이 이름의 모듈은 어디 있는가?" — 파일시스템, zip, 메모리 등을 탐색.
2. **Loader (로더)**: 찾은 위치에서 모듈 코드를 읽어 컴파일.
3. **Module 객체 생성 + 본문 실행**: 새 모듈 객체를 만들어 코드를 실행.

`sys.meta_path`에 등록된 finder들이 차례로 시도되고, 처음으로 찾은 finder가 로더를 반환한다.

### 6.2 `sys.modules` 캐시

import 시스템은 모듈을 만들기 직전에 `sys.modules[name] = module`로 등록한다. **본문이 실행 중에도 이미 등록되어 있다.** 이게 순환 임포트 일부 케이스에서 동작하는 이유. 단, 본문이 끝나기 전에 다른 모듈이 그 모듈의 속성에 접근하면 `AttributeError` 가능.

### 6.3 패키지의 `__path__` 속성

```python
import os.path
print(os.path.__path__)
# AttributeError (단일 모듈은 __path__ 없음)

import os
print(os.__path__)
# ['/usr/lib/python3.12/os']
```

`__path__`는 패키지(`__init__.py`가 있는 폴더)에만 있는 속성. **존재 여부로 패키지/모듈을 구별**할 수 있다. di_container의 `scan_package`도 이 패턴을 그대로 사용.

### 6.4 `pkgutil`의 finder 추상화

`pkgutil.walk_packages`는 finder를 통해 모듈을 찾으므로 **파일시스템뿐 아니라 zip, egg 같은 비-파일 패키지도 자동 지원**한다. 직접 `os.listdir(package.__path__[0])`로 폴더를 훑는 단순 구현보다 견고.

### 6.5 `importlib.invalidate_caches()`

런타임에 새 파일이 디스크에 추가되어도 finder 캐시 때문에 보이지 않을 수 있다. 동적으로 추가된 파일을 임포트하려면 `importlib.invalidate_caches()`를 호출해야 한다. 보통은 신경 쓸 필요 없지만, 플러그인 시스템에서 가끔 필요.

---

## 7. 흔한 함정

### 7.1 `__init__.py`에서 무거운 작업

`scan_package`는 **모든 모듈의 본문을 실행**한다. `__init__.py`에 무거운 초기화 코드(DB 연결, 외부 API 호출)가 있으면 부트스트랩이 느려진다. 임포트 시점엔 가벼운 일만 해야 한다.

### 7.2 임포트 에러를 삼키지 않기

```python
for _, modname, _ in pkgutil.walk_packages(path, prefix=prefix):
    importlib.import_module(modname)        # 에러 시 그대로 전파
```

특정 모듈이 import error를 일으키면 부트스트랩 자체가 실패한다. 의도. **개발 중에는 이게 더 안전** — 등록 안 된 클래스를 늦게 발견하는 것보다 시작 시점에 실패가 명확.

`onerror` 콜백으로 우회 가능하지만 디버깅을 어렵게 만들 수 있다.

### 7.3 순환 임포트

```python
# users.py
from .services import UserService    # 등록되어 있어야 의존성 해결 가능
@injectable
class UserRepo: ...

# services.py
from .users import UserRepo          # 위와 순환!
@injectable
class UserService:
    def __init__(self, repo: UserRepo): ...
```

DI 컨테이너의 의존성 그래프 순환 검출과는 별개로, **임포트 자체의 순환**이 발생할 수 있다. 타입 힌트만 필요하면 `from __future__ import annotations`나 `TYPE_CHECKING` 가드로 회피.

### 7.4 네임스페이스 패키지 (PEP 420)

`__init__.py` 없는 폴더도 Python 3.3+에서는 네임스페이스 패키지로 인식된다. `__path__`가 list가 아니라 `_NamespacePath` 객체. `pkgutil.walk_packages`는 둘 다 잘 처리하지만, 직접 파일시스템 순회 코드는 깨질 수 있다.

---

## 8. 정리

- `importlib.import_module(name)`: 문자열 이름을 모듈 객체로. import 문과 동일.
- `pkgutil.walk_packages(path, prefix=)`: 패키지 트리를 재귀적으로 순회.
- DI 컨테이너의 `scan_package`는 이 둘을 묶어 **부트스트랩 시점에 데코레이터 부수효과를 모두 실행**시킨다.
- `__path__` 유무로 패키지/모듈 구별, `sys.modules` 캐싱으로 중복 임포트 방지.
- "임포트는 부수효과"라는 모델은 `@injectable`, `@app.route`, `Django models` 같은 **선언형 등록 패턴**의 공통 기반.
