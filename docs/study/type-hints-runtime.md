# 런타임에서의 타입 힌트 — `typing.get_type_hints` vs `param.annotation`

> Python의 타입 힌트는 정적 분석용처럼 보이지만, 런타임에 직접 읽을 수도 있다.
> di_container가 의존성 주입을 위해 매개변수 타입을 알아내는 그 메커니즘.

---

## 1. 두 가지 접근 방법

매개변수의 타입을 런타임에 가져오는 방법은 두 가지다:

```python
import inspect, typing

def f(x: "User") -> None: ...

# 방법 A: inspect의 Parameter.annotation
sig = inspect.signature(f)
print(sig.parameters['x'].annotation)         # 'User' (문자열일 수 있음!)

# 방법 B: typing.get_type_hints
print(typing.get_type_hints(f))               # {'x': User, 'return': None}  ← 실제 타입 객체
```

겉보기엔 비슷해 보이지만 **forward reference와 `from __future__ import annotations` 환경에서 결과가 다르다.**

---

## 2. forward reference 문제

상호 참조하는 두 클래스를 정의할 때:

```python
class A:
    def __init__(self, b: "B") -> None:        # B가 아직 정의 안 됨 → 문자열로
        self.b = b

class B:
    def __init__(self, a: A) -> None:           # A는 정의됐으니 객체로
        self.a = a
```

`inspect`로 본 `A.__init__`의 `b` 매개변수:
```python
import inspect
sig = inspect.signature(A.__init__)
print(sig.parameters['b'].annotation)         # 'B' (문자열)
print(type(sig.parameters['b'].annotation))   # <class 'str'>
```

이걸로 의존성 주입을 시도하면 "registry에 'B' 문자열이 없다"는 에러가 난다. **`B` 클래스 객체를 키로 등록했기 때문이다.**

`typing.get_type_hints()`는 이 문자열을 `eval()`해서 실제 클래스로 변환한다:
```python
print(typing.get_type_hints(A.__init__))      # {'b': <class 'B'>, 'return': type(None)}
```

이게 di_container가 `param.annotation` 대신 `get_type_hints`를 우선 쓰는 이유.

---

## 3. `from __future__ import annotations` (PEP 563)

이 import를 넣으면 **모든 어노테이션이 자동으로 문자열로 저장**된다.

```python
from __future__ import annotations

def f(x: int, y: list[str]) -> dict:        # 모든 어노테이션 문자열화
    pass

print(f.__annotations__)
# {'x': 'int', 'y': 'list[str]', 'return': 'dict'}    ← 전부 문자열!
```

이 모드에서는 `param.annotation`이 항상 문자열이라 `inspect`만으로는 타입을 알 수 없다. `get_type_hints()`만이 정답을 준다.

> Python 3.14에서 이 동작이 deferred evaluation으로 표준화될 예정이다 (PEP 649). 그때까지는 `get_type_hints` 사용이 안전한 길.

---

## 4. di_container의 사용 패턴

`container.py`에서:

```python
def _resolve_kwargs(self, cls, _path):
    if cls.__init__ is object.__init__:
        return {}

    sig = inspect.signature(cls.__init__)
    try:
        hints = typing.get_type_hints(cls.__init__)    # 우선 시도
    except NameError:                                  # forward ref 미해결
        hints = {}

    kwargs = {}
    for name, param in sig.parameters.items():
        if name == "self":
            continue
        if name not in hints:
            if param.default is inspect.Parameter.empty:
                raise MissingTypeHintError(...)
            continue
        dep_type = hints[name]                         # 실제 타입 객체
        kwargs[name] = self._resolve(dep_type, _path + [cls])
    return kwargs
```

`get_type_hints`가 실패하면(미해결 forward ref) 빈 dict로 fallback. 이런 안전망 덕분에 다양한 사용자 코드에서 깨지지 않는다.

---

## 5. CPython 내부 동작

### 5.1 `__annotations__`은 어디에 저장되나

함수의 어노테이션은 `func.__annotations__`에 dict로 저장된다.

```python
def f(x: int, y: str = "hi") -> None: ...
print(f.__annotations__)        # {'x': int, 'y': str, 'return': None}
```

CPython 컴파일러(`Python/compile.c`)는 `def` 처리 시 어노테이션 표현식을 평가해 dict를 만들고, `MAKE_FUNCTION` 명령에 어노테이션 플래그(`0x04`)를 세워 함수 객체에 부착한다. 즉 **함수 정의 시점에 어노테이션이 한 번 평가**된다.

### 5.2 PEP 563의 lazy 어노테이션

`from __future__ import annotations`를 켜면 컴파일러는 어노테이션 표현식을 **`compile(..., mode='eval')`로 평가하지 않고 그냥 문자열로 박는다**. 이래서 사용자가 명시적으로 평가(`eval`/`get_type_hints`)할 때까지 지연된다.

### 5.3 `typing.get_type_hints`의 동작

내부적으로 (`Lib/typing.py`):

1. 타깃 객체(`func` 또는 `cls`)의 `__annotations__`를 가져온다.
2. 클래스라면 MRO를 따라가며 부모의 `__annotations__`도 합친다.
3. 각 값이 **문자열이면** `eval(value, globalns, localns)`로 평가.
4. `Optional`, `Union`, forward ref 객체(`ForwardRef`)를 풀어 정규화.
5. `include_extras=False`(기본)이면 `Annotated[X, ...]`에서 `X`만 남긴다.

`globalns`/`localns`는 보통 함수가 정의된 모듈의 전역/로컬을 사용한다. 그래서 forward ref가 그 네임스페이스 안에 정의돼 있으면 자동으로 풀린다.

### 5.4 `_eval_type` 재귀

`get_type_hints`의 핵심은 `typing._eval_type` 재귀 함수다. `list[Optional[User]]` 같은 중첩된 타입도 한 단계씩 풀어가며 forward ref를 해결한다.

---

## 6. 흔한 함정

### 6.1 클래스 레벨 어노테이션도 가능

```python
class User:
    id: int
    name: str = "anon"

print(User.__annotations__)       # {'id': int, 'name': str}
```

dataclass가 이 dict를 읽어 `__init__`을 자동 생성한다.

### 6.2 매개변수 이름이 `self`/`cls`일 때

`inspect.signature(cls.__init__)`는 `self`도 매개변수로 포함시킨다. 의존성 주입에서는 직접 걸러내야 한다 (`if name == "self": continue`).

### 6.3 `Optional[X]` 처리는 별도 작업

```python
from typing import Optional, get_type_hints, get_origin, get_args

def f(x: Optional[int]) -> None: ...

hints = get_type_hints(f)
print(hints['x'])                 # int | None  (Python 3.10+) 또는 Optional[int]
print(get_origin(hints['x']))     # typing.Union  (또는 types.UnionType)
print(get_args(hints['x']))       # (int, NoneType)
```

`Union`/`Optional`을 풀려면 `typing.get_origin`과 `typing.get_args`를 같이 써야 한다. di_container는 단순화를 위해 이 케이스를 비범위로 두었다 (design.md 1.3).

### 6.4 클래스 본문에서 self 참조 (forward ref)

```python
class Tree:
    def __init__(self, parent: "Tree" = None) -> None: ...
```

자기 자신을 참조하면 정의 시점에 클래스가 아직 완성되지 않았으므로 문자열 forward ref로 적는다. `get_type_hints(Tree.__init__)`로 풀린다.

---

## 7. 정리

- 런타임 타입 힌트 조회는 두 경로 — `param.annotation`(원본)과 `typing.get_type_hints()`(해결됨).
- forward reference나 `from __future__ import annotations`가 있으면 **`get_type_hints` 필수**.
- 어노테이션은 함수 객체의 `__annotations__` dict에 저장되며, lazy 모드(PEP 563)에서는 문자열로 박힌다.
- DI 컨테이너처럼 의존성 그래프를 만드는 도구는 **항상 `get_type_hints`를 우선 사용**하고, `try/except NameError`로 안전망을 둬야 한다.
