# `@` 데코레이터 문법의 작동 원리

> di_container의 `@injectable`이 인자 없는 형태와 인자 있는 형태를 모두 지원하는 비밀.
> `@`는 마법이 아니라 **함수 호출의 문법 설탕(syntactic sugar)**일 뿐이다.

---

## 1. `@`는 한 줄짜리 함수 호출이다

```python
@injectable
class A: ...
```

이 코드를 파이썬은 내부적으로 이렇게 해석한다:

```python
class A: ...
A = injectable(A)            # @는 이걸 위에 한 줄로 줄여 쓰는 문법
```

핵심은:
1. `@이름` 다음 줄에 정의된 객체(클래스든 함수든)가
2. **그 이름의 함수에 인자로 전달되고**
3. **반환값이 원래 이름에 다시 묶인다**

함수 데코레이터도 동일하다:

```python
@my_logger
def hello(): ...
# == hello = my_logger(hello)
```

---

## 2. `@injectable`이 두 가지 호출 형태를 모두 지원하는 이유

di_container의 `decorators.py`:

```python
from .registry import register
from .scopes import Scope


def injectable(cls=None, *, scope: Scope = Scope.SINGLETON):

    def wrap(target_cls):
        register(target_cls, scope)
        return target_cls

    if cls is None:
        return wrap
    return wrap(cls)
```

이 한 함수가 두 가지 사용법을 모두 처리한다:

| 사용법 | `@` 옆에 와야 하는 것 |
|--------|---------------------|
| `@injectable` (괄호 없음) | 클래스를 받아 클래스를 돌려주는 함수 → `injectable` 자체 |
| `@injectable(scope=Scope.PROTOTYPE)` (괄호 있음) | 클래스를 받아 클래스를 돌려주는 함수 → `injectable(...)`의 **반환값** |

### 형태 1: `@injectable` (괄호 없음)

```python
@injectable
class A: ...
# == A = injectable(A)
```

- 파이썬이 `A`를 첫 인자(`cls`)에 직접 넣어 호출.
- 함수 안에서 `cls = A` (None이 아님).
- `if cls is None` 분기를 건너뛰고 `return wrap(cls)` 실행.
- `wrap(A)`가 `register(A, Scope.SINGLETON)` 후 `A`를 그대로 반환.
- 결과: `A = wrap(A) = A` (등록되었고, 원본 클래스가 그대로 `A`에 묶임).

### 형태 2: `@injectable(scope=Scope.PROTOTYPE)` (괄호 있음)

```python
@injectable(scope=Scope.PROTOTYPE)
class B: ...
# == B = injectable(scope=Scope.PROTOTYPE)(B)
#                  ─────────1단계────────  2단계
```

**두 번 호출**된다. `@` 옆에 적힌 게 클래스가 아니라 **호출식**이기 때문.

**1단계** — `injectable(scope=Scope.PROTOTYPE)` 호출:
- `cls`는 위치 인자가 없으므로 기본값 `None`.
- `if cls is None` 분기로 들어가 `return wrap`.
- 반환값은 `wrap`이라는 **함수**.

**2단계** — 그 함수에 `B`가 적용됨:
- `B = wrap(B)`.
- `wrap`은 클로저라서 1단계의 `scope=Scope.PROTOTYPE`을 기억하고 있음.
- `register(B, Scope.PROTOTYPE)` 실행 후 `B` 반환.

---

## 3. 한 줄 추적

```python
# 형태 1
@injectable                          # ① injectable(A) 호출
class A: ...                         # ② cls=A → wrap(A) → register + A 반환
                                     # ③ A = (그 반환된 A)

# 형태 2
@injectable(scope=Scope.PROTOTYPE)   # ① injectable(cls=None, scope=PROTOTYPE) → wrap 함수 반환
class B: ...                         # ② 반환된 wrap에 B 적용 → wrap(B) → register + B 반환
                                     # ③ B = (그 반환된 B)
```

---

## 4. 분기 한 줄 한 줄의 의미

```python
def injectable(cls=None, *, scope: Scope = Scope.SINGLETON):
    def wrap(target_cls):                    # 클로저. 외부 변수 scope를 캡처.
        register(target_cls, scope)
        return target_cls

    if cls is None:                          # "괄호 있는 형태"인가?
        return wrap                          # → 클래스를 받을 함수만 돌려줌 (아직 등록 안 함)
    return wrap(cls)                         # "괄호 없는 형태"인가? → 즉시 등록하고 클래스 반환
```

핵심 한 마디:
- **`return wrap(cls)`**: 클래스를 이미 받았으니 즉시 등록.
- **`return wrap`**: 아직 클래스 못 받았으니, 받을 함수만 넘긴다.

`@`는 두 경우 모두에 대해 똑같이 "옆 객체를 함수에 넣고 반환값을 다시 묶는다"는 일만 한다. 두 형태를 만든 건 함수 본문의 분기.

---

## 5. 왜 `*`가 필요한가

```python
def injectable(cls=None, *, scope=Scope.SINGLETON):
                       ^
```

`*`는 **그 뒤의 모든 인자를 키워드 전용으로 강제**한다.

이유: `@injectable(scope=Scope.PROTOTYPE)` 형태에서 사용자가 실수로 `@injectable(Scope.PROTOTYPE)`처럼 위치 인자로 줄까봐. `*` 덕분에 `scope=`를 빼먹으면 `TypeError`가 나서 즉시 잡힌다.

---

## 6. 직접 실험해 보면 명확해진다

```python
def trace(cls=None, *, label="default"):
    print(f"trace(cls={cls!r}, label={label!r}) called")

    def wrap(target):
        print(f"  wrap({target.__name__}) called with label={label!r}")
        return target

    if cls is None:
        print("  → returning wrap (factory mode)")
        return wrap
    print("  → returning wrap(cls) directly")
    return wrap(cls)


@trace
class X: pass

@trace(label="custom")
class Y: pass
```

출력:
```
trace(cls=<class 'X'>, label='default') called
  → returning wrap(cls) directly
  wrap(X) called with label='default'
trace(cls=None, label='custom') called
  → returning wrap (factory mode)
  wrap(Y) called with label='custom'
```

`X`는 함수 한 번에 모든 게 끝났고, `Y`는 두 번 호출(팩토리 → 적용)된 것이 출력 순서로 보인다.

---

## 7. CPython 내부에서 어떻게 처리되나

`@`는 컴파일 단계에서 **바이트코드 호출 시퀀스로 변환**된다. 마법이 없다는 걸 `dis` 모듈로 직접 본다.

### 7.1 컴파일된 바이트코드 비교

```python
import dis

def make_class_with_deco():
    @injectable
    class A: pass

dis.dis(make_class_with_deco)
```

핵심 명령어 (Python 3.12 기준 — 버전마다 일부 다름):
```
LOAD_NAME            injectable           ← @ 옆의 이름을 스택에
PUSH_NULL                                  ← 호출 준비
LOAD_BUILD_CLASS                           ← class 빌더 함수 로드
... (클래스 본문 코드 객체 만들기)
CALL                                        ← class A 생성
CALL                                        ← injectable(A) 호출
STORE_NAME           A                     ← 결과를 A에 저장
```

핵심: **`STORE_NAME A`**가 가장 마지막에 한 번만 일어난다는 것. `class A: pass`의 결과를 곧바로 `injectable`에 넘기고, 그 반환값을 `A`라는 이름에 묶는다. `A = injectable(A)`와 정확히 동일한 시퀀스.

### 7.2 CPython 컴파일러의 변환 규칙

CPython 소스의 `Python/compile.c`와 AST(`Python/Python.asdl`)를 보면, `ClassDef`/`FunctionDef` 노드는 `decorator_list` 필드를 가진다. 컴파일러는:

1. 클래스/함수 객체를 만든다 (`MAKE_FUNCTION` 또는 `LOAD_BUILD_CLASS` + `CALL`).
2. `decorator_list`에 들어간 각 데코레이터를 **역순으로** 호출한다 (가장 가까운 `@`가 가장 안쪽).
3. 마지막 결과를 `STORE_NAME`/`STORE_FAST`로 원래 이름에 묶는다.

```python
@A
@B
@C
def f(): ...
# == f = A(B(C(f)))   ← 안쪽부터 풀린다
```

스택에 차례로 `f` → `C(f)` → `B(C(f))` → `A(B(C(f)))`이 쌓이고, 최종값이 `f`에 저장된다.

### 7.3 클래스 데코레이터는 PEP 3129 (Python 3.0+)

함수 데코레이터는 PEP 318 (Python 2.4)에서, **클래스 데코레이터는 PEP 3129 (Python 3.0)**에서 추가됐다. CPython 내부에서는 둘 다 같은 `decorator_list` 처리 코드를 공유하므로, 동작 원리는 완전히 동일하다.

### 7.4 데코레이터 적용 시점 = "클래스 본문 실행 직후"

```python
class A:
    print("body running")        # 클래스 본문 실행
# 본문 끝나면 type()으로 클래스 객체 만들어짐
# 그 직후 데코레이터들이 호출됨
```

이 순서는 `__init_subclass__`/`__set_name__` 같은 다른 훅과의 상대적 시점과도 맞물린다. 컴파일러는 `(클래스 본문 → type(...) → __set_name__ → __init_subclass__ → 데코레이터)` 순서를 보장한다.

---

## 8. 정리

- `@deco`는 `이름 = deco(이름)`의 줄임말.
- `@deco(args)`는 `이름 = deco(args)(이름)`의 줄임말 (두 번 호출).
- 두 형태를 모두 지원하려면 함수가 **첫 인자가 클래스인지 None인지**로 분기.
  - 클래스 → 즉시 처리 후 반환 (`return wrap(cls)`).
  - None → 클래스를 받을 함수를 돌려줌 (`return wrap`).
- 그래서 `@injectable`도 `@injectable(scope=...)`도 모두 "클래스가 함수에 들어가고 반환값이 다시 묶인다"는 같은 메커니즘으로 동작한다.
- CPython 내부에서는 `LOAD_NAME → CALL → STORE_NAME` 시퀀스로 컴파일되며, 여러 데코레이터는 안쪽부터 풀린다.

이 패턴은 `pytest.fixture`, `functools.lru_cache`, FastAPI의 `@app.get` 등 **표준 라이브러리와 주요 프레임워크 곳곳에 똑같이 등장**한다. 한 번 익혀두면 다른 데코레이터를 읽을 때도 그대로 적용된다.
