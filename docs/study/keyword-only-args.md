# 키워드 전용 인자 (`*` 분리자)

> di_container의 `def injectable(cls=None, *, scope=Scope.SINGLETON)`에서 `*`의 의미.
> 그리고 `def bootstrap(package_name, *, eager=True)`처럼 곳곳에 쓰이는 이유.

---

## 1. 기본 문법

```python
def f(a, b, *, c, d):
    print(a, b, c, d)

f(1, 2, c=3, d=4)        # OK
f(1, 2, 3, 4)            # TypeError: f() takes 2 positional arguments but 4 were given
```

`*` 뒤에 정의된 매개변수는 **반드시 키워드로만** 호출할 수 있다.

| 위치 | 의미 |
|------|------|
| `*` 앞 | 위치 또는 키워드 인자 (`POSITIONAL_OR_KEYWORD`) |
| `*` 뒤 | 키워드 전용 (`KEYWORD_ONLY`) |
| `**kwargs` | 임의의 키워드 (`VAR_KEYWORD`) |

---

## 2. di_container에서의 사용

```python
def injectable(cls=None, *, scope: Scope = Scope.SINGLETON):
    ...

@injectable                                  # cls=A, scope=Scope.SINGLETON (기본값)
class A: ...

@injectable(scope=Scope.PROTOTYPE)           # cls=None, scope=Scope.PROTOTYPE
class B: ...

@injectable(Scope.PROTOTYPE)                 # TypeError!  (위치 인자 금지)
class C: ...
```

### 왜 강제하는가

`@injectable(Scope.PROTOTYPE)`처럼 위치 인자로 받는 걸 허용하면 사용자가 헷갈릴 수 있다:
- "이건 cls인가, scope인가?"
- 첫 매개변수가 `cls=None`이라 위치로 주면 cls에 들어가서 의미가 망가진다.

`*`가 있으면 **반드시 `scope=`를 붙여야** 하므로 의도가 코드에 드러난다.

---

## 3. 다른 활용 사례

### 3.1 `bootstrap` 함수

```python
def bootstrap(package_name: str, *, eager: bool = True) -> Container:
    ...

bootstrap("examples.simple_app")                # OK
bootstrap("examples.simple_app", eager=False)   # OK
bootstrap("examples.simple_app", False)         # TypeError
```

`eager=False`처럼 **불리언 플래그를 위치로 넘기지 못하게** 강제 → 가독성 향상.

### 3.2 `dataclass` 자체도 같은 패턴

```python
def dataclass(cls=None, /, *, init=True, repr=True, eq=True, ...):
    ...

@dataclass                          # cls=A, 모든 옵션 기본값
class A: ...

@dataclass(frozen=True)             # cls=None → 팩토리 모드
class B: ...
```

`@injectable`이 모방한 패턴이 바로 이것. **두 형태(괄호 없음/괄호 있음)를 모두 지원하면서 옵션을 키워드 전용으로 강제**하는 표준 관용구.

### 3.3 `print()` 빌트인

```python
print("a", "b", sep=", ", end="\n")
# *args (위치)는 출력할 값들, sep/end는 키워드 전용
```

`print` 시그니처 (대략):
```python
def print(*objects, sep=" ", end="\n", file=None, flush=False):
```

`*objects` 뒤에 오는 모든 매개변수는 자동으로 키워드 전용이 된다.

---

## 4. `/`로 위치 전용 강제 (PEP 570, Python 3.8+)

`*`의 반대편엔 `/`가 있다. **그 앞은 위치 전용**.

```python
def f(a, b, /, c, d):
    print(a, b, c, d)

f(1, 2, 3, 4)         # OK
f(1, 2, c=3, d=4)     # OK
f(a=1, b=2, c=3, d=4) # TypeError: f() got some positional-only arguments passed as keyword arguments: 'a, b'
```

| 위치 | kind |
|------|------|
| `/` 앞 | `POSITIONAL_ONLY` |
| `/`와 `*` 사이 | `POSITIONAL_OR_KEYWORD` |
| `*` 뒤 | `KEYWORD_ONLY` |

C로 구현된 빌트인(예: `dict.get(key, default)`)에서 키 이름이 의미 없을 때 자주 쓴다.

---

## 5. CPython 내부 동작

### 5.1 코드 객체에 저장되는 정보

함수의 매개변수 분류는 컴파일 시점에 결정되어 `__code__`에 박힌다.

```python
def f(a, b=1, *args, c, d=2, **kwargs): pass

print(f.__code__.co_argcount)         # 2 (a, b — 위치 또는 키워드)
print(f.__code__.co_posonlyargcount)  # 0 (/ 앞 매개변수 수)
print(f.__code__.co_kwonlyargcount)   # 2 (c, d — 키워드 전용)
print(f.__code__.co_varnames)         # ('a', 'b', 'args', 'c', 'd', 'kwargs')
```

`*args`/`**kwargs`는 별도 비트플래그로:
```python
import inspect
print(f.__code__.co_flags & inspect.CO_VARARGS)      # 4 (있음)
print(f.__code__.co_flags & inspect.CO_VARKEYWORDS)  # 8 (있음)
```

### 5.2 호출 시 인자 매칭 알고리즘

CPython의 `Python/ceval.c`(`_PyEval_EvalCode`)는 함수 호출 시 다음 순서로 인자를 매칭한다:

1. **위치 인자**를 `co_argcount` 만큼 매개변수에 채운다 (위치 전용 + 위치/키워드).
2. 남은 위치 인자가 있으면 `*args`(있으면)에, 없으면 `TypeError`.
3. **키워드 인자** dict를 순회. 매개변수 이름이면 채운다.
   - 위치 전용 매개변수에 키워드로 들어오면 `**kwargs`(있으면)에, 없으면 `TypeError`.
4. 키워드 전용 매개변수가 안 채워졌으면 `__kwdefaults__`에서 기본값 보충.
5. 여전히 빈 매개변수가 있으면 `TypeError: missing required argument`.

이 알고리즘이 `*`/`/` 분리자의 강제 동작을 만든다.

### 5.3 컴파일 시점의 검증

`def f(a, *, b, a)` 같은 중복 이름은 **컴파일 시점에 즉시 SyntaxError**. 런타임에 도달하지 않는다.

### 5.4 `inspect.Parameter.kind`로 분류 확인

```python
import inspect

def f(a, b=1, /, c=2, *args, d, e=3, **kwargs): pass

for name, p in inspect.signature(f).parameters.items():
    print(name, p.kind)
# a POSITIONAL_ONLY
# b POSITIONAL_ONLY
# c POSITIONAL_OR_KEYWORD
# args VAR_POSITIONAL
# d KEYWORD_ONLY
# e KEYWORD_ONLY
# kwargs VAR_KEYWORD
```

`inspect`가 이 분류를 손쉽게 보여주는 도구.

---

## 6. 흔한 함정

### 6.1 `*` 단독 vs `*args`

```python
def f(a, *, b): ...           # *는 분리자, *args 아님
def g(a, *args, b): ...       # *args + 키워드 전용 b
```

`*` 자체는 **이름 없는 분리자**. `*args`는 **가변 위치 인자를 받는 매개변수**. 둘 다 "그 뒤는 키워드 전용"이라는 효과는 같다.

### 6.2 `**kwargs`만으로 키워드 전용 효과 흉내

```python
def f(**kwargs):
    scope = kwargs.get('scope', Scope.SINGLETON)
```

가능하지만 시그니처가 의도를 안 드러낸다. `*, scope=...`가 훨씬 명시적.

### 6.3 위치 전용 + 키워드 인자

```python
def f(a, /, **kwargs): ...
f(1, a=2)              # OK! (위치 전용 a와 키워드 a는 별개로 취급, kwargs={'a': 2})
```

위치 전용 매개변수와 같은 이름의 키워드 인자가 **`**kwargs`로 들어간다**. 처음 보면 헷갈림.

---

## 7. 정리

- `*` 뒤의 매개변수는 **반드시 키워드로** 호출 (POSITIONAL_OR_KEYWORD → KEYWORD_ONLY).
- 불리언 플래그/옵션을 키워드로 강제해 호출이 의도와 일치하도록 하는 핵심 도구.
- `/` (3.8+)는 반대로 위치 전용을 강제.
- CPython 컴파일러가 `co_argcount`/`co_kwonlyargcount`에 정보를 박고, 호출 시점에 위 알고리즘으로 매칭.
- `@injectable`/`@dataclass`/`bootstrap` 등 **두 형태 호출을 지원하는 데코레이터/팩토리**에서 옵션 인자를 안전하게 분리하는 데 필수.
