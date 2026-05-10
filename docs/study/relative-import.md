# 상대 임포트 — `from .module import X`

> di_container 내부 모듈 사이의 임포트(`from .registry import register`)에서 점(`.`)의 의미.
> 그리고 절대 임포트와 무엇이 다른지.

---

## 1. 절대 vs 상대

```python
# 절대 임포트 — 패키지 루트부터 풀 경로
from mini_di.registry import register

# 상대 임포트 — 현재 모듈 기준 상대 경로
from .registry import register
```

di_container의 `decorators.py`처럼 **같은 패키지 안의 다른 모듈**을 가져올 때는 상대 임포트가 더 안전하고 짧다.

---

## 2. 점 개수의 의미

```python
from . import sibling          # 같은 패키지의 sibling 모듈
from .sibling import X         # 같은 패키지의 sibling 모듈에서 X
from .. import parent_sibling  # 상위 패키지의 모듈
from ..pkg2 import Y           # 상위 패키지 안의 pkg2에서 Y
```

| 문법 | 의미 |
|------|------|
| `.` | 현재 패키지 |
| `..` | 부모 패키지 |
| `...` | 조부모 패키지 (가독성 떨어져 비추) |

```
mini_di/
├── __init__.py
├── decorators.py    ← from .registry import ...
├── registry.py
├── scopes.py
└── container.py     ← from .registry import ...
                       from .scopes import ...
                       from .exceptions import ...
```

`decorators.py`의 `.` = `mini_di` 패키지 자체. `from .registry import register`는 `from mini_di.registry import register`와 동등하지만 **패키지 이름에 의존하지 않는다.**

---

## 3. 상대 임포트의 장점

### 3.1 패키지 이름 변경에 강함

```python
# 절대 임포트
from mini_di.registry import register     # mini_di → my_di로 바꾸면 모든 파일 수정 필요

# 상대 임포트
from .registry import register             # 패키지 이름 바뀌어도 그대로 동작
```

### 3.2 의도가 명확

```python
from .registry import register
```

→ "내부 모듈"이라는 신호. 외부 라이브러리와 즉시 구별된다.

```python
from registry import register
```

→ 보는 사람이 "이게 내부야 외부야?" 헷갈린다.

### 3.3 짧다

`from mini_di.exceptions import (...)` 보다 `from .exceptions import (...)`가 깔끔.

---

## 4. di_container 내부 사용 예

```python
# decorators.py
from .registry import register
from .scopes import Scope


# container.py
from .registry import get as registry_get, all_components
from .scopes import Scope
from .exceptions import (
    NotRegisteredError,
    MissingTypeHintError,
    CircularDependencyError,
)


# __init__.py — 공개 API 재노출
from .scopes import Scope
from .decorators import injectable
from .container import Container, bootstrap
from .exceptions import (...)
```

내부 모듈은 모두 상대 임포트, `__init__.py`에서 모아 외부 노출.

---

## 5. CPython 내부 동작

### 5.1 `__package__`/`__name__` 속성

모든 모듈은 두 속성을 가진다:

| 속성 | 의미 | 예 |
|------|------|---|
| `__name__` | 정규 모듈 이름 | `"mini_di.decorators"` |
| `__package__` | 소속 패키지 이름 | `"mini_di"` |

상대 임포트는 **`__package__`를 기준**으로 해석된다.

```python
# decorators.py 안에서
print(__name__)        # mini_di.decorators
print(__package__)     # mini_di

# from .registry import register
# == from mini_di.registry import register
```

CPython 컴파일러는 `from . import X`를 만나면 `IMPORT_NAME` 바이트코드에 `level=1`을 함께 넣는다. import 시스템은 그 level과 `__package__`를 결합해 절대 경로를 계산한다.

### 5.2 `IMPORT_NAME` 바이트코드 인자

```python
import dis

# 절대 임포트
dis.dis("from mini_di.registry import register")
#  IMPORT_NAME      mini_di.registry        (level=0)

# 상대 임포트
dis.dis("from .registry import register")
#  IMPORT_NAME      registry                (level=1)
```

`level=0`이면 절대, `level≥1`이면 상대. import 시스템(`Lib/importlib/_bootstrap.py`의 `_find_and_load`)에서 level만큼 `__package__`를 거슬러 올라간 뒤 이름을 결합.

### 5.3 메인 모듈에서 상대 임포트가 안 되는 이유

```python
# main.py (직접 실행)
from .helper import x
# ImportError: attempted relative import with no known parent package
```

직접 실행한 스크립트는 `__name__ == "__main__"`이고 `__package__`가 비어 있다. 상대 임포트의 기준점이 없으므로 실패. **`-m` 플래그로 모듈로 실행**해야 `__package__`가 채워진다.

```bash
python -m examples.simple_app.main      # OK
python examples/simple_app/main.py      # 상대 임포트 실패 가능
```

di_container의 `python -m examples.simple_app.main` 안내가 이 이유.

### 5.4 `__init__.py` 실행 순서

```python
from .registry import register
```

이 줄이 처음 평가될 때 import 시스템:
1. `__package__` 확인 (`"mini_di"`).
2. level=1만큼 거슬러 올라감 → `mini_di`.
3. `mini_di` 패키지가 `sys.modules`에 없으면 임포트 (= `__init__.py` 실행).
4. `mini_di.registry` 임포트 (= `registry.py` 실행).
5. 거기서 `register` 이름을 가져와 현재 네임스페이스에 묶음.

`__init__.py`가 먼저 실행되는 점이 미묘. 순환 임포트의 원인이 되기도 한다.

---

## 6. 흔한 함정

### 6.1 `from . import x` vs `from .x import y`

```python
from . import sibling          # 같은 패키지에서 sibling 모듈을 통째로
from .sibling import y         # sibling 모듈에서 이름 y만
```

둘 다 가능. 명시적으로 어느 부분을 가져오느냐의 차이.

### 6.2 패키지 안에서 자기 자신 임포트는 비추

```python
# mini_di/registry.py
from .registry import ...      # 자기 자신을 임포트 (가능하지만 무의미)
from . import registry         # 가능 (mini_di.__init__에서 registry로 접근)
```

대부분 코드 잘못 짠 신호.

### 6.3 `__init__.py`에 너무 많은 부수효과

```python
# mini_di/__init__.py
from .container import bootstrap
bootstrap("...")               # 임포트만 했는데 부트스트랩이 일어남 → 위험
```

`__init__.py`는 **공개 API 재노출** 정도만. 실제 부트스트랩은 사용자가 명시적으로 호출하도록 두는 게 안전.

### 6.4 함수 안 임포트로 순환 회피

```python
# container.py 끝부분
def bootstrap(package_name: str, *, eager: bool = True) -> Container:
    from .scanner import scan_package    # ← 함수 안에서 임포트
    ...
```

`container ↔ scanner` 사이에 순환 가능성이 있을 때, **함수 본문 안에서 임포트**하면 모듈 본문 실행 시점이 아닌 함수 호출 시점으로 미뤄진다. 순환 회피 관용구.

---

## 7. 정리

- `from .module import X`는 현재 모듈의 `__package__`를 기준으로 상대 경로.
- 점 하나는 현재 패키지, 점 둘은 부모 패키지.
- CPython은 `IMPORT_NAME` 바이트코드의 `level` 인자로 절대/상대를 구별하고, `__package__`를 거슬러 올라가 절대 경로를 계산.
- 직접 실행한 스크립트는 `__package__`가 없어 상대 임포트 실패 → **`-m` 모듈 모드로 실행**.
- 패키지 내부는 상대 임포트, 외부 노출은 `__init__.py` 재노출이 표준 패턴.
