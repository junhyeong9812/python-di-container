# `@dataclass(frozen=True)` — 불변 데이터 클래스

> di_container의 `ComponentMeta`가 `frozen=True`로 선언된 이유.
> dataclass가 어떻게 boilerplate를 자동 생성하고, `frozen`이 어떻게 불변성을 강제하는지.

---

## 1. dataclass란

`@dataclass`는 클래스 정의에서 **`__init__`, `__repr__`, `__eq__` 등을 자동 생성**하는 데코레이터다 (PEP 557, Python 3.7+).

```python
from dataclasses import dataclass

@dataclass
class ComponentMeta:
    cls: type
    scope: Scope
```

이 한 줄로 다음이 자동 생성된다:

```python
def __init__(self, cls: type, scope: Scope):
    self.cls = cls
    self.scope = scope

def __repr__(self):
    return f"ComponentMeta(cls={self.cls!r}, scope={self.scope!r})"

def __eq__(self, other):
    if other.__class__ is self.__class__:
        return (self.cls, self.scope) == (other.cls, other.scope)
    return NotImplemented
```

### 자동 생성 대상

| 메서드 | 기본 | 옵션 |
|--------|------|------|
| `__init__` | 자동 생성 | `init=False`로 끔 |
| `__repr__` | 자동 생성 | `repr=False`로 끔 |
| `__eq__` | 자동 생성 | `eq=False`로 끔 |
| `__hash__` | 조건부 (`frozen=True`이면 생성) | `unsafe_hash=True` 강제 가능 |
| `__lt__/__le__/__gt__/__ge__` | 안 만듦 | `order=True`로 켬 |

---

## 2. `frozen=True`의 효과

```python
@dataclass(frozen=True)
class ComponentMeta:
    cls: type
    scope: Scope

m = ComponentMeta(cls=A, scope=Scope.SINGLETON)
m.cls = B               # FrozenInstanceError!
```

`frozen=True`는 다음을 한다:

1. `__setattr__`/`__delattr__`를 오버라이드해 **속성 변경을 차단**.
2. 자동으로 `__hash__`를 생성 (불변이므로 안전하게 해시 가능).
3. dict 키나 set 멤버로 사용 가능.

---

## 3. di_container에서의 활용

```python
@dataclass(frozen=True)
class ComponentMeta:
    cls: type
    scope: Scope


_registry: dict[type, ComponentMeta] = {}
```

왜 frozen이 적합한가:
- **메타데이터는 변하지 않는다**: 등록 시점에 결정되고 이후 수정되지 않는다.
- **버그 차단**: 누군가 `meta.scope = Scope.PROTOTYPE`로 바꾸려 하면 즉시 에러.
- **해시 가능**: 필요시 `set[ComponentMeta]`나 dict 키로 사용 가능.

---

## 4. 주요 옵션 종합

```python
@dataclass(
    init=True,          # __init__ 생성 (기본 True)
    repr=True,          # __repr__ 생성 (기본 True)
    eq=True,            # __eq__ 생성 (기본 True)
    order=False,        # __lt__ 등 비교 메서드 생성
    unsafe_hash=False,  # __hash__ 강제 생성 (frozen 아닌데도)
    frozen=False,       # 불변
    match_args=True,    # 패턴 매칭용 __match_args__ 생성 (3.10+)
    kw_only=False,      # 모든 필드를 키워드 전용으로 (3.10+)
    slots=False,        # __slots__ 자동 생성 (3.10+)
)
class X: ...
```

### `slots=True` (Python 3.10+)

```python
@dataclass(slots=True)
class Compact:
    x: int
    y: int
```

`__slots__` 자동 생성으로 메모리 절약 + 속도 향상. 단, 동적 속성 추가 불가.

### `kw_only=True` (Python 3.10+)

자세한 건 inheritance 프로젝트의 `study/dataclass-inheritance.md` 참조 — 상속 시 필드 순서 함정을 피할 때 유용.

---

## 5. `field()`로 세밀한 제어

```python
from dataclasses import dataclass, field

@dataclass
class Config:
    name: str
    tags: list[str] = field(default_factory=list)   # 가변 기본값은 factory로
    secret: str = field(repr=False)                  # __repr__에서 제외
    derived: int = field(init=False, default=0)     # __init__ 인자에서 제외
```

### 가변 기본값 함정

```python
@dataclass
class Bad:
    items: list = []        # ValueError: mutable default ... use default_factory
```

dataclass는 가변 기본값을 **금지**한다. 모든 인스턴스가 같은 list를 공유하는 고전적 버그를 막기 위해. `field(default_factory=list)`를 쓴다.

---

## 6. CPython 내부 동작

### 6.1 코드 생성은 `exec()`로 한다

`@dataclass`는 마법이 아니라 **클래스 본문이 끝난 시점에 `__init__` 등의 소스 문자열을 만들어 `exec()`**하는 데코레이터다 (소스: `Lib/dataclasses.py`의 `_create_fn`).

```python
# 대략적인 내부 구현 흐름
def _create_fn(name, args, body, ...):
    text = f"def {name}({args}):\n  {body}"
    exec(text, globals_dict, local_dict)
    return local_dict[name]
```

### 6.2 필드 수집 흐름

1. 클래스 본문 실행 후, dataclass가 클래스를 받는다.
2. `cls.__annotations__`를 순회해 필드 목록 추출.
3. 부모 dataclass의 필드도 MRO 순으로 합침.
4. 각 필드에 대해 `field()` 메타데이터를 정규화.
5. `__init__/__repr__/__eq__` 소스를 문자열로 빌드.
6. `exec()`로 함수 객체 생성, 클래스에 부착.

### 6.3 frozen의 구현

```python
def __setattr__(self, name, value):
    raise FrozenInstanceError(f"cannot assign to field {name!r}")

def __delattr__(self, name):
    raise FrozenInstanceError(f"cannot delete field {name!r}")
```

dataclass가 `frozen=True`이면 위 두 메서드를 클래스에 부착한다. 단 `__init__` 안에서는 `object.__setattr__(self, ...)`를 직접 호출해 우회한다 (그래야 초기화가 가능).

### 6.4 `__hash__` 결정 규칙

| `eq` | `frozen` | 결과 |
|------|----------|------|
| True | True | `__hash__` 자동 생성 |
| True | False | `__hash__ = None` (해시 불가, dict 키로 못 씀) |
| False | False | 부모의 `__hash__` 유지 |
| False | True | 부모의 `__hash__` 유지 |

`unsafe_hash=True`로 강제 가능하지만 이름 그대로 위험 (변경되는 객체를 해시하면 dict 깨짐).

### 6.5 dataclass는 메타클래스가 아니다

Pydantic 같은 도구는 메타클래스를 쓰지만, 표준 dataclass는 **데코레이터**다. 그래서 클래스의 `type(...)`은 여전히 `type`. 이 단순함 덕분에 다른 메타클래스(예: `ABCMeta`, `EnumMeta`)와 자유롭게 조합 가능.

---

## 7. 흔한 함정

### 7.1 frozen 클래스에서 후처리 속성 추가

```python
@dataclass(frozen=True)
class M:
    x: int

    def __post_init__(self):
        self.y = self.x * 2     # FrozenInstanceError!
```

`__post_init__`에서도 `self.y = ...`는 막힌다. 회피하려면 `object.__setattr__(self, "y", ...)`로 우회. 보통 그럴 필요가 있으면 frozen이 아니라 일반 dataclass가 더 적합하다.

### 7.2 `__eq__` 덕분에 dict 키가 가능해지지만 `__hash__`는 별도

`@dataclass`는 `eq=True`이면 `__hash__`를 None으로 설정 → set/dict 키로 못 씀. **`frozen=True` + `eq=True` 조합**이라야 키로 안전하게 쓸 수 있다.

### 7.3 상속 시 필드 순서 함정 (kw_only로 회피)

```python
@dataclass
class P:
    a: int
    b: int = 0       # default

@dataclass
class C(P):
    c: int           # default 없음 → TypeError
```

자세한 건 inheritance 프로젝트의 `study/dataclass-inheritance.md` 참조.

---

## 8. 정리

- `@dataclass`는 클래스 정의 시점에 `__init__`/`__repr__`/`__eq__` 소스를 빌드해 `exec()`로 부착하는 데코레이터.
- `frozen=True`는 `__setattr__`/`__delattr__`를 막아 불변을 강제하고, 자동으로 `__hash__`를 생성한다.
- DI 컨테이너의 `ComponentMeta`처럼 **변하지 않는 메타데이터**에 적합. 버그 차단 + 해시 가능 + dict 키로 안전.
- 가변 기본값은 `field(default_factory=...)`로, 세밀 제어는 `field()`로.
