# `inspect` 모듈 — 런타임 내부 검사

> 함수와 클래스의 시그니처, 매개변수 종류, 소스 코드, 호출 스택을 **런타임에** 코드로 들여다보는 표준 라이브러리.
> di_container의 `Container.resolve`가 `inspect.signature`로 `__init__`을 읽어 의존성을 주입하는 그 도구.

---

## 1. 핵심 함수: `inspect.signature()`

함수/메서드/클래스의 시그니처를 **객체로** 받아 다룰 수 있다.

```python
import inspect

def greet(name: str, age: int = 20, *args, **kwargs) -> str:
    return f"Hello {name}"

sig = inspect.signature(greet)
print(sig)              # (name: str, age: int = 20, *args, **kwargs) -> str
print(type(sig))        # <class 'inspect.Signature'>
```

`Signature` 객체는 다음 두 속성이 핵심:

| 속성 | 내용 |
|------|------|
| `sig.parameters` | `OrderedDict` of 매개변수 이름 → `Parameter` 객체 |
| `sig.return_annotation` | 반환 타입 어노테이션 (없으면 `Signature.empty`) |

---

## 2. `Parameter` 객체와 `kind`

```python
for name, param in sig.parameters.items():
    print(name, param.kind, param.default, param.annotation)
```

매개변수의 종류는 5가지:

| `param.kind` | 의미 | 예시 |
|------|------|------|
| `POSITIONAL_ONLY` | 위치 전용 (`/` 앞) | `def f(x, /)` |
| `POSITIONAL_OR_KEYWORD` | 일반 인자 (가장 흔함) | `def f(x)` |
| `VAR_POSITIONAL` | `*args` | `def f(*args)` |
| `KEYWORD_ONLY` | 키워드 전용 (`*` 뒤) | `def f(*, x)` |
| `VAR_KEYWORD` | `**kwargs` | `def f(**kwargs)` |

`Parameter` 객체의 주요 속성:

| 속성 | 의미 |
|------|------|
| `param.name` | 매개변수 이름 (문자열) |
| `param.kind` | 위 5종 중 하나 |
| `param.default` | 기본값 (없으면 `Parameter.empty` sentinel) |
| `param.annotation` | 타입 어노테이션 (없으면 `Parameter.empty`) |

### `Parameter.empty` 감지 패턴

```python
if param.default is inspect.Parameter.empty:
    # 기본값 없음
    ...
```

`==` 대신 `is`를 쓴다. `empty`는 sentinel(고유한 단일 객체)이라 동일성 비교가 정확하다.

---

## 3. di_container에서 어떻게 쓰이나

`container.py`의 `_resolve_kwargs`를 그대로 옮기면:

```python
def _resolve_kwargs(self, cls, _path):
    if cls.__init__ is object.__init__:        # __init__ 미정의 → object의 것
        return {}

    sig = inspect.signature(cls.__init__)      # __init__ 시그니처 객체
    try:
        hints = typing.get_type_hints(cls.__init__)   # 타입 힌트 해석
    except NameError:
        hints = {}

    kwargs = {}
    for name, param in sig.parameters.items():
        if name == "self":
            continue
        if name not in hints:
            if param.default is inspect.Parameter.empty:
                raise MissingTypeHintError(...)
            continue
        dep_type = hints[name]
        kwargs[name] = self._resolve(dep_type, _path + [cls])
    return kwargs
```

핵심 흐름:
1. `inspect.signature(cls.__init__)`로 `__init__` 시그니처를 객체화.
2. `sig.parameters`를 순회하며 각 매개변수의 이름·기본값을 본다.
3. 타입 힌트는 `typing.get_type_hints`로 별도 해결 (`param.annotation`보다 안정적, 자세한 건 `type-hints-runtime.md` 참조).
4. 의존성 타입을 키로 해서 다시 `resolve` 재귀.

---

## 4. 그 외 자주 쓰이는 inspect 도구

### 4.1 객체 종류 판별

```python
inspect.isfunction(obj)
inspect.isclass(obj)
inspect.ismethod(obj)
inspect.iscoroutinefunction(obj)    # async def 함수인지
inspect.isgeneratorfunction(obj)
```

### 4.2 클래스 멤버 둘러보기

```python
inspect.getmembers(SomeClass, predicate=inspect.isfunction)
inspect.getmro(SomeClass)           # Method Resolution Order 튜플
```

### 4.3 소스 코드 가져오기

```python
inspect.getsource(greet)            # 함수 소스 코드 문자열
inspect.getsourcefile(greet)        # 정의된 파일 경로
inspect.getsourcelines(greet)       # (소스 줄 리스트, 시작 줄 번호)
```

### 4.4 호출 스택 분석

```python
def foo():
    frame = inspect.currentframe()
    print(frame.f_code.co_name)     # 'foo'
    print(inspect.stack())          # 전체 스택 프레임
```

디버거나 traceback 도구가 내부적으로 쓰는 기능.

---

## 5. `inspect`의 실제 활용처

DI 컨테이너 외에도 곳곳에 쓰인다:

| 도구 | 용도 |
|------|------|
| `pytest` fixture | 테스트 함수 시그니처를 보고 어떤 fixture를 주입할지 결정 |
| FastAPI / Pydantic | 핸들러 인자의 타입 힌트로 검증·문서 자동 생성 |
| `functools.wraps` | 원본 함수 시그니처 보존을 위해 내부에서 사용 |
| 데코레이터 작성 | 원본 함수 정보를 검사·변형 |
| 디버거 / 로깅 | 호출 스택, 변수 상태 분석 |

---

## 6. 흔한 함정

### 6.1 `param.annotation`은 문자열일 수 있다

`from __future__ import annotations`나 forward reference(`"User"` 처럼 문자열로 감싼 타입)가 사용되면 `param.annotation`이 **타입 객체가 아니라 문자열**로 들어온다.

```python
def f(x: "User"): ...
sig = inspect.signature(f)
print(sig.parameters['x'].annotation)   # 'User' (문자열)
```

이 때문에 di_container는 `typing.get_type_hints()`를 우선 사용한다 — 문자열을 실제 타입 객체로 해석해 준다.

### 6.2 `__init__` 미정의 시 `object.__init__`이 잡힌다

```python
class A: pass
print(inspect.signature(A.__init__))    # 사실상 object의 __init__이라 부정확한 정보
```

di_container는 이 케이스를 `if cls.__init__ is object.__init__:`으로 미리 잘라낸다.

### 6.3 C로 구현된 빌트인은 시그니처 조회가 실패할 수 있다

```python
inspect.signature(int)         # 동작
inspect.signature(int.__add__) # ValueError 가능 (C 함수)
```

순수 파이썬 코드만 다룰 때는 문제없지만, C 확장이 섞이면 `try/except`가 필요하다.

---

## 7. CPython 내부에서 어떻게 동작하나

### 7.1 함수 객체의 메타데이터는 어디에 있나

모든 함수 객체는 C 구조체 `PyFunctionObject`(소스: `Objects/funcobject.c`)이며, 다음 속성에 시그니처 정보가 흩어져 있다:

| 속성 | 내용 | 출처 |
|------|------|------|
| `func.__code__` | 코드 객체 (`PyCodeObject`) | 컴파일된 바이트코드 + 메타정보 |
| `func.__defaults__` | 위치 인자 기본값 튜플 | `def f(x=1, y=2)`의 `(1, 2)` |
| `func.__kwdefaults__` | 키워드 전용 인자 기본값 dict | `def f(*, k=3)`의 `{'k': 3}` |
| `func.__annotations__` | 타입 어노테이션 dict | `{'x': int, 'return': str}` |
| `func.__code__.co_varnames` | 모든 지역 변수 이름 (매개변수 포함) | 컴파일 결과 |
| `func.__code__.co_argcount` | 위치 인자 개수 | 컴파일 결과 |
| `func.__code__.co_kwonlyargcount` | 키워드 전용 인자 개수 | 컴파일 결과 |
| `func.__code__.co_flags` | `*args`/`**kwargs` 존재 여부 비트플래그 | `CO_VARARGS = 0x04`, `CO_VARKEYWORDS = 0x08` |

`inspect.signature()`는 이 속성들을 **순수 파이썬 코드로** 조합해 `Signature` 객체를 만든다. 즉 `inspect`는 마법이 아니라 함수 객체에 이미 존재하는 정보를 보기 좋게 포장하는 도우미다.

### 7.2 직접 들여다보기

```python
def greet(name: str, age: int = 20, *args, **kwargs) -> str:
    return f"Hello {name}"

print(greet.__code__.co_argcount)        # 2 (name, age)
print(greet.__code__.co_kwonlyargcount)  # 0
print(greet.__code__.co_varnames)        # ('name', 'age', 'args', 'kwargs')
print(greet.__defaults__)                # (20,)
print(greet.__annotations__)             # {'name': str, 'age': int, 'kwargs': ..., 'return': str}

# *args/**kwargs 비트플래그
import inspect
flags = greet.__code__.co_flags
print(flags & inspect.CO_VARARGS)        # 4 (CO_VARARGS 비트 ON)
print(flags & inspect.CO_VARKEYWORDS)    # 8 (CO_VARKEYWORDS 비트 ON)
```

`inspect.Signature.from_callable()`는 이 정보를 모아 `Signature(parameters=[...])` 객체를 만든다.

### 7.3 시그니처 캐싱

`inspect.signature()`는 비싼 호출은 아니지만, CPython은 시그니처를 함수 객체의 **`__signature__` 속성**에 캐싱하는 메커니즘을 인정한다. C 확장 모듈(빌트인)이 자체 시그니처를 노출하려면 `__text_signature__`(C 레벨 문자열)에 시그니처를 적어두면, `inspect`가 파싱해서 사용한다.

### 7.4 `typing.get_type_hints` vs `param.annotation`

`param.annotation`은 `func.__annotations__`에서 그대로 가져온 값. `from __future__ import annotations`가 활성화되면 **모든 어노테이션이 문자열로 저장**된다 (PEP 563). `typing.get_type_hints()`는 이 문자열을 `eval()`로 다시 해석해 실제 타입 객체로 돌려준다 — 그래서 forward reference도 처리된다. 자세한 내용은 `type-hints-runtime.md` 참조.

### 7.5 `Parameter.empty`는 왜 sentinel인가

```python
class _empty: pass
Parameter.empty = _empty
```

`None`이나 `0` 같은 값은 사용자가 실제 기본값으로 쓸 수 있어서 "기본값 없음"을 표현할 수 없다. `inspect`는 모듈 내부에 단 하나의 sentinel 클래스를 만들어 두고, **`is` 비교로만 식별**한다 (`==`는 `__eq__` 오버로드에 영향받을 수 있어서 `is`가 더 안전). 이 패턴은 표준 라이브러리 곳곳에서 같은 이유로 등장한다 (`object()`, `dataclasses.MISSING` 등).

---

## 8. 정리

- `inspect.signature()` 한 함수만 알면 의존성 주입, 자동 라우팅, 데코레이터 작성의 절반이 끝난다.
- `param.kind`로 인자 종류를 분류, `param.default is Parameter.empty`로 기본값 유무 판단.
- 타입 힌트를 다룰 땐 `param.annotation`보다 `typing.get_type_hints()`가 안전.
- 함수 객체는 `__code__`/`__defaults__`/`__annotations__`에 시그니처 정보를 분산 저장하며, `inspect`는 이를 조립해 보여주는 표준 어댑터다.
- DI 컨테이너 = "inspect로 시그니처 읽고 → 의존성 그래프 만들고 → 인스턴스 생성하고 → 캐시"의 한 줄 요약.
