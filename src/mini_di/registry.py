from dataclasses import dataclass  # @dataclass 데코레이터. __init__/__repr__/__eq__ 자동 생성.

from .scopes import Scope  # 점 하나는 같은 패키지(mini_di) 안의 모듈을 가리키는 상대 임포트.


@dataclass(frozen=True)  # 클래스 데코레이터. frozen=True는 인스턴스 속성을 불변(immutable)으로 만든다.
class ComponentMeta:  # 데이터 보관용 클래스. dataclass가 boilerplate(__init__ 등)를 자동 생성.
    cls: type  # 인스턴스 필드. type은 "클래스 객체 자체"를 받는 타입 표시.
    scope: Scope  # Scope enum 값을 받는 필드.


_registry: dict[type, ComponentMeta] = {}  # 모듈 전역 변수. 모듈이 처음 임포트될 때 1회만 초기화된다.


def register(cls: type, scope: Scope) -> None:  # 모듈 레벨 함수. 클래스 외부에 정의된 일반 함수.
    _registry[cls] = ComponentMeta(cls=cls, scope=scope)  # dict에 키-값 할당. 같은 키면 값을 덮어쓴다.


def get(cls: type) -> ComponentMeta | None:  # 반환 타입 표기에 X | None 사용 (Python 3.10+ 문법).
    return _registry.get(cls)  # dict.get은 키가 없으면 None을 돌려준다 (KeyError가 발생하지 않는다).


def all_components() -> list[type]:  # 등록된 모든 클래스를 리스트로 반환하는 함수.
    return list(_registry.keys())  # dict.keys()는 view 객체이므로 list()로 복사해 돌려준다.


def clear() -> None:  # 테스트용. 등록 상태를 비우는 함수.
    _registry.clear()  # dict의 인스턴스 메서드. 모든 키-값을 삭제한다 (dict 자체는 유지).