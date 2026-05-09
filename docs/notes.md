# Python `inspect` 모듈과 의존성 주입(DI) 컨테이너 동작 원리

> 런타임에 함수·클래스의 메타데이터를 읽어내는 `inspect` 모듈과, 이를 활용해 동작하는 DI 컨테이너의 내부 흐름을 정리합니다.

---

## 1. `inspect` 모듈 개요

Python 표준 라이브러리로, **함수·클래스·모듈 같은 객체의 내부 정보를 런타임에 들여다보기 위한 도구**입니다. 시그니처, 소스 코드, 정의 위치, 인자 종류 등을 코드로 확인할 수 있습니다.

### 1.1 함수 시그니처 확인 — `inspect.signature()`

```python
import inspect

def greet(name: str, age: int = 20, *args, **kwargs) -> str:
    return f"Hello {name}"

sig = inspect.signature(greet)
print(sig)  # (name: str, age: int = 20, *args, **kwargs) -> str

for name, param in sig.parameters.items():
    print(name, param.kind, param.default, param.annotation)
```

`param.kind`가 가질 수 있는 값:

| 종류 | 의미 |
|------|------|
| `POSITIONAL_OR_KEYWORD` | 일반 인자 |
| `VAR_POSITIONAL` | `*args` |
| `VAR_KEYWORD` | `**kwargs` |
| `KEYWORD_ONLY` | 키워드 전용 인자 |
| `POSITIONAL_ONLY` | 위치 전용 인자 |

### 1.2 소스 코드 가져오기

```python
inspect.getsource(greet)       # 함수 소스 코드 문자열
inspect.getsourcefile(greet)   # 정의된 파일 경로
inspect.getsourcelines(greet)  # (소스 줄 리스트, 시작 줄 번호)
```

### 1.3 객체 종류 판별

```python
inspect.isfunction(obj)
inspect.isclass(obj)
inspect.ismethod(obj)
inspect.iscoroutinefunction(obj)  # async def 함수인지
inspect.isgeneratorfunction(obj)
```

### 1.4 클래스 멤버 둘러보기

```python
inspect.getmembers(SomeClass, predicate=inspect.isfunction)
inspect.getmro(SomeClass)  # Method Resolution Order
```

### 1.5 호출 스택 분석

```python
def foo():
    frame = inspect.currentframe()
    print(frame.f_code.co_name)  # 'foo'
    print(inspect.stack())       # 전체 스택
```

---

## 2. `inspect`의 실제 활용처

- **데코레이터 작성**: 원본 함수 시그니처를 보존하거나 검사
- **DI 프레임워크**: 함수·생성자 인자를 보고 자동으로 의존성 주입
- **FastAPI / Pydantic**: 타입 힌트를 읽어 검증 및 문서 자동 생성
- **pytest**: fixture 시스템이 어떤 fixture를 주입할지 결정
- **디버거 / 테스트 도구**: 호출 스택과 프레임 분석

---

## 3. DI 컨테이너의 동작 원리

DI 라이브러리(Spring, FastAPI의 `Depends`, Dagger 등)가 어떻게 의존성을 자동으로 연결하는지 단계별로 살펴봅니다.

### 3.1 전체 흐름 요약

```
[등록] → [의존성 그래프 분석] → [위상 정렬] → [인스턴스화] → [컨테이너 보관] → [주입]
```

### 3.2 1단계 — 컴포넌트 스캔 (등록)

`@Component`, `@Service`, `@Injectable` 같은 데코레이터가 붙은 클래스를 찾아내 레지스트리에 등록합니다. **이 시점에는 인스턴스를 만들지 않고**, 클래스 객체(설계도)만 보관합니다.

```python
_registry = {}

def injectable(cls):
    _registry[cls] = cls  # 클래스 자체를 보관
    return cls

@injectable
class UserRepository: ...

@injectable
class UserService:
    def __init__(self, repo: UserRepository): ...
```

스캔 방식은 두 가지로 나뉩니다.

- **패키지 순회 방식** (Spring 스타일): 지정된 패키지를 재귀적으로 스캔
- **임포트 시점 등록 방식** (Python 데코레이터 스타일): 모듈이 임포트될 때 데코레이터가 자동 등록

### 3.3 2단계 — 의존성 그래프 분석

각 클래스의 `__init__` 시그니처를 `inspect`로 읽어 어떤 의존성이 필요한지 파악합니다.

```python
sig = inspect.signature(UserService.__init__)
for name, param in sig.parameters.items():
    if name == 'self':
        continue
    dep_type = param.annotation  # UserRepository
    # → UserService는 UserRepository에 의존한다고 기록
```

이렇게 만들어진 의존성 그래프를 **위상 정렬(topological sort)** 해서 "누구부터 만들어야 하는지" 순서를 결정합니다. `UserRepository`를 먼저 만들어야 `UserService`를 만들 수 있기 때문입니다. 순환 의존성이 있으면 이 단계에서 에러가 발생합니다.

### 3.4 3단계 — 인스턴스화 & 컨테이너 보관

**싱글톤 컨테이너**라 불리는 dict에 인스턴스를 캐싱하고, 같은 타입을 다시 요청하면 캐시된 인스턴스를 그대로 반환합니다.

```python
_container = {}  # {클래스: 인스턴스}

def resolve(cls):
    if cls in _container:
        return _container[cls]  # 이미 있으면 재사용 (포인팅)

    sig = inspect.signature(cls.__init__)
    kwargs = {}
    for name, param in sig.parameters.items():
        if name == 'self':
            continue
        kwargs[name] = resolve(param.annotation)  # 재귀적으로 해결

    instance = cls(**kwargs)
    _container[cls] = instance  # 캐싱
    return instance
```

---

## 4. 알아두면 좋은 디테일

### 4.1 모든 객체가 싱글톤은 아니다 — 스코프(Scope)

Spring 기준으로 다음 스코프가 있습니다.

| 스코프 | 설명 |
|--------|------|
| `singleton` | 앱 전체에서 1개 (기본) |
| `prototype` | 요청할 때마다 새 인스턴스 |
| `request` | HTTP 요청당 1개 |
| `session` | 세션당 1개 |

컨테이너는 스코프에 따라 캐싱 전략을 다르게 가져갑니다.

### 4.2 스캔 시점 — Eager vs Lazy

| 방식 | 동작 | 트레이드오프 |
|------|------|-------------|
| **Eager** (Spring 기본) | 시작 시 모든 컴포넌트 인스턴스화 | 시작은 느리지만 런타임 안정적 |
| **Lazy** | 처음 요청될 때 인스턴스화 | 시작은 빠르지만 첫 호출이 느림 |

### 4.3 주입 단위는 보통 생성자

DI는 일반적으로 **클래스의 생성자(`__init__`) 시그니처**를 보고 의존성을 주입합니다. 메서드 단위 주입(method injection)도 존재하지만 덜 흔하며, FastAPI의 `Depends()`처럼 라우트 핸들러 인자로 주입하는 패턴이 그 예입니다.

### 4.4 타입 힌트가 핵심 키

`param.annotation`으로 얻은 타입을 레지스트리에서 찾는 방식이 일반적이라, **타입 힌트가 없으면 동작하지 않습니다**. 옛날 Spring은 XML이나 `@Autowired` + 이름 매칭을 썼지만, 모던한 DI 프레임워크는 거의 모두 타입 기반입니다.

---

## 5. 정리

DI 컨테이너의 동작은 결국 다음 한 줄로 요약됩니다.

> **클래스를 등록 → 시그니처 inspect → 의존성 그래프 분석 → 순서대로 인스턴스화 → 컨테이너에 보관 → 필요한 곳에 같은 참조 주입**

"별도 메모리에 올려서 포인팅한다"는 직관은 정확히 **컨테이너(dict)에 인스턴스를 캐싱하고 같은 참조를 재사용한다**는 것을 가리킵니다. 컴포넌트 스캔이 전체를 훑어 등록한 뒤, 필요한 시점에 한 번 만들어진 인스턴스가 모든 의존자에게 공유되는 구조입니다.
