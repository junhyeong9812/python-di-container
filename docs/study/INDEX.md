# di_container 스터디 문서 인덱스

> di_container 프로젝트에서 사용된 Python 문법과 표준 라이브러리 기능을 주제별로 정리한 문서들.
> 각 문서는 **사용법 → 프로젝트 적용 → CPython 내부 처리 → 함정**의 흐름으로 구성.

## 주제별 문서

| 문서 | 주제 | 프로젝트 등장 위치 |
|------|------|------------------|
| [decorator-syntax.md](decorator-syntax.md) | `@` 데코레이터 문법 (괄호 없음/있음 두 형태 분기) | `decorators.py`의 `@injectable` |
| [inspect-module.md](inspect-module.md) | `inspect` 모듈로 시그니처 런타임 조회 | `container.py`의 `_resolve_kwargs` |
| [type-hints-runtime.md](type-hints-runtime.md) | `typing.get_type_hints` vs `param.annotation` | `container.py`의 forward ref 해결 |
| [enum-class.md](enum-class.md) | `Enum` 클래스와 EnumMeta 메타클래스 | `scopes.py`의 `Scope` |
| [dataclass-frozen.md](dataclass-frozen.md) | `@dataclass(frozen=True)` 불변 데이터 클래스 | `registry.py`의 `ComponentMeta` |
| [keyword-only-args.md](keyword-only-args.md) | `*` 분리자로 키워드 전용 인자 강제 | `injectable(cls=None, *, scope=...)`, `bootstrap(*, eager=...)` |
| [dynamic-import.md](dynamic-import.md) | `importlib` + `pkgutil`로 패키지 트리 자동 임포트 | `scanner.py`의 `scan_package` |
| [relative-import.md](relative-import.md) | `from .module import` 상대 임포트 | 모든 내부 모듈 간 import |

## 학습 권장 순서

이 프로젝트를 처음 읽는다면:

1. **[decorator-syntax.md](decorator-syntax.md)** — `@injectable`이 동작하는 원리 (가장 마법처럼 보이는 부분)
2. **[keyword-only-args.md](keyword-only-args.md)** — `*` 의미 (모든 데코레이터 시그니처의 기본)
3. **[inspect-module.md](inspect-module.md)** — DI 컨테이너의 핵심 도구
4. **[type-hints-runtime.md](type-hints-runtime.md)** — 의존성 타입 추출의 정확한 방법
5. **[enum-class.md](enum-class.md)** — `Scope`의 동작 원리
6. **[dataclass-frozen.md](dataclass-frozen.md)** — `ComponentMeta` 설계 의도
7. **[relative-import.md](relative-import.md)** — 패키지 내부 결선
8. **[dynamic-import.md](dynamic-import.md)** — 부트스트랩 시점 자동 등록

## 참고

- 각 문서 끝의 "정리" 절은 **체크리스트** 용도. 다 이해했는지 자가 점검에 사용.
- 코드 예시는 모두 동작 검증된 것. 직접 REPL에 붙여 실행해 보면 학습 효과가 크다.
- CPython 내부 동작 절은 "왜 이렇게 동작하는가"를 이해하려는 사람용. 처음 읽을 때 건너뛰어도 무방.

## 다음 단계

상속(Inheritance) 관련 학습 문서는 [`/home/jun/project/python/inheritance/docs/study/INDEX.md`](../../../inheritance/docs/study/INDEX.md) 참조.
