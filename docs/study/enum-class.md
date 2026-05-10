# `Enum` 클래스 — 열거형의 정체

> di_container의 `Scope.SINGLETON`/`Scope.PROTOTYPE`이 동작하는 메커니즘.
> Enum 멤버는 **클래스 변수처럼 보이지만 실은 그 클래스의 인스턴스**다.

---

## 1. 가장 기본 사용

```python
from enum import Enum

class Scope(Enum):
    SINGLETON = "singleton"
    PROTOTYPE = "prototype"

print(Scope.SINGLETON)          # Scope.SINGLETON
print(Scope.SINGLETON.value)    # singleton
print(Scope.SINGLETON.name)     # SINGLETON
print(type(Scope.SINGLETON))    # <enum 'Scope'>
```

### 멤버는 자기 자신의 인스턴스

```python
print(isinstance(Scope.SINGLETON, Scope))   # True
print(Scope.SINGLETON is Scope.SINGLETON)   # True (싱글톤 보장)
```

같은 멤버는 **반드시 동일 객체**다 (`is` 비교 OK). 이 보장이 Enum의 가장 큰 가치 중 하나.

---

## 2. 비교/순회

```python
print(Scope.SINGLETON == Scope.SINGLETON)   # True
print(Scope.SINGLETON == "singleton")       # False (값과는 비교 안 됨)

for member in Scope:
    print(member.name, member.value)
# SINGLETON singleton
# PROTOTYPE prototype
```

### 값/이름으로 멤버 가져오기

```python
Scope("singleton")    # 값으로 → Scope.SINGLETON
Scope["SINGLETON"]    # 이름으로 → Scope.SINGLETON
```

설정 파일에서 문자열로 받은 값을 enum으로 변환할 때 자주 쓴다.

---

## 3. di_container에서의 활용

```python
class ComponentMeta:
    cls: type
    scope: Scope                 # 타입 안전 (문자열보다 안전)
```

`scope`는 `Scope.SINGLETON` 또는 `Scope.PROTOTYPE`만 받는다. IDE 자동완성이 동작하고, 오타가 나면 즉시 잡힌다.

```python
@injectable                                  # default scope=Scope.SINGLETON
class A: pass

@injectable(scope=Scope.PROTOTYPE)
class B: pass
```

### 내부 분기

```python
if meta.scope == Scope.SINGLETON and cls in self._instances:
    return self._instances[cls]
```

`==` 비교가 안전한 이유는 같은 멤버가 항상 같은 객체이기 때문. `is` 비교도 동일하게 동작하지만 코드 가독성을 위해 `==`을 쓰기도 한다.

---

## 4. Enum 변형들

### 4.1 `IntEnum` — 정수처럼 동작

```python
from enum import IntEnum

class Status(IntEnum):
    OK = 200
    NOT_FOUND = 404

print(Status.OK == 200)       # True (정수와 비교 가능)
print(Status.OK + 1)          # 201
```

HTTP 상태 코드, 비트플래그처럼 **정수와 자유롭게 섞어 써야 하는** 도메인에 적합.

### 4.2 `StrEnum` (Python 3.11+)

```python
from enum import StrEnum

class Color(StrEnum):
    RED = "red"
    BLUE = "blue"

print(Color.RED == "red")     # True (문자열과 비교 가능)
```

3.10 이하에서는 `class Color(str, Enum)` 패턴으로 흉내낸다.

### 4.3 `Flag` — 비트 OR/AND

```python
from enum import Flag, auto

class Permission(Flag):
    READ = auto()      # 1
    WRITE = auto()     # 2
    EXECUTE = auto()   # 4

p = Permission.READ | Permission.WRITE
print(p)              # Permission.READ|WRITE
print(Permission.READ in p)  # True
```

### 4.4 `auto()` — 값 자동 부여

```python
from enum import Enum, auto

class Direction(Enum):
    NORTH = auto()    # 1
    EAST = auto()     # 2
    SOUTH = auto()    # 3
    WEST = auto()     # 4
```

값 자체가 의미 없을 때 (단순 구분자) 깔끔.

---

## 5. CPython 내부 동작

### 5.1 EnumMeta 메타클래스

`Enum`은 **`EnumMeta`(또는 `EnumType`, Python 3.11+) 메타클래스로 만들어진 클래스**다 (소스: `Lib/enum.py`).

```python
class Scope(Enum):
    SINGLETON = "singleton"
    PROTOTYPE = "prototype"

print(type(Scope))              # <class 'enum.EnumType'>
print(type(type(Scope)))        # <class 'type'>
```

### 5.2 클래스 본문 실행 → 멤버 변환

```python
class Scope(Enum):
    SINGLETON = "singleton"     # ① 클래스 본문에서 그냥 클래스 변수처럼 할당
```

이 시점에 `SINGLETON`은 평범한 문자열 `"singleton"`. 그런데 클래스 본문이 끝나면:

② **`EnumMeta.__new__`가 실행되어** 클래스 본문의 dict를 스캔.
③ 비-callable, 비-언더스코어 이름은 모두 **enum 멤버로 변환**된다.
④ 각 멤버는 `Scope("singleton")` 형태로 `Scope`의 인스턴스가 됨.
⑤ 같은 값을 두 번 쓰면 두 번째는 첫 번째의 alias가 된다 (객체는 하나).

### 5.3 멤버는 클래스 자신의 인스턴스

```python
isinstance(Scope.SINGLETON, Scope)    # True

# Scope.SINGLETON은 사실 Scope.__call__("singleton")과 등가
```

그래서 `type(Scope.SINGLETON) is Scope`이 성립한다.

### 5.4 싱글톤 보장 메커니즘

`EnumMeta`는 내부 `_value2member_map_` dict로 값 → 멤버 매핑을 유지하고, `Scope("singleton")`처럼 호출하면 **새 객체를 만들지 않고 캐시된 멤버를 반환**한다. `Scope("singleton") is Scope.SINGLETON`이 항상 True인 이유.

### 5.5 멤버 보호

```python
Scope.SINGLETON = "other"     # AttributeError: cannot reassign member
```

`EnumMeta.__setattr__`가 멤버 재할당을 차단한다.

---

## 6. 흔한 함정

### 6.1 멤버 안에 메서드 정의도 가능

```python
class Color(Enum):
    RED = "red"
    BLUE = "blue"

    def is_warm(self) -> bool:
        return self == Color.RED

print(Color.RED.is_warm())    # True
```

함수는 멤버로 변환되지 않는다 (callable이라 자동 제외).

### 6.2 Enum끼리는 상속 불가

```python
class A(Enum):
    X = 1

class B(A):                   # 멤버가 추가된 enum은 상속 불가
    Y = 2
# TypeError: Cannot extend enumerations
```

멤버를 가지지 않은 enum만 상속할 수 있다 (믹스인 패턴).

### 6.3 값 비교 vs 멤버 비교

```python
Scope.SINGLETON == "singleton"   # False (안전: 값과 직접 비교 안 됨)
Scope("singleton") == Scope.SINGLETON  # True
```

문자열을 받으면 `Scope(...)`로 명시적으로 변환하는 게 안전. `IntEnum`/`StrEnum`은 예외 (의도적으로 값과 비교 가능).

### 6.4 `Enum` 멤버를 dict 키로 쓰면 안전

```python
m = {Scope.SINGLETON: 1, Scope.PROTOTYPE: 2}
m[Scope.SINGLETON]     # 1
```

해시 가능하고 같은 멤버가 같은 객체라 키 충돌 없이 안전.

---

## 7. 정리

- Enum 멤버는 **자기 자신의 클래스 인스턴스**이며 싱글톤이 보장된다.
- 메타클래스(`EnumMeta`/`EnumType`)가 클래스 본문 dict를 스캔해 멤버 객체를 만들어낸다.
- `is` 비교가 안전하고, 값으로(`Scope("singleton")`) 또는 이름으로(`Scope["SINGLETON"]`) 멤버를 얻을 수 있다.
- DI 컨테이너처럼 **고정된 옵션 집합을 타입 안전하게 표현**할 때 문자열보다 항상 우월하다 (오타 방지, IDE 자동완성, 타입 체커 호환).
- 변형: `IntEnum`, `StrEnum`, `Flag`, `auto()`로 도메인에 맞게 선택.
