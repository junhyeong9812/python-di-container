from .registry import register  # 같은 패키지의 registry 모듈에서 register 함수만 가져온다.
from .scopes import Scope  # Scope enum.


def injectable(cls=None, *, scope: Scope = Scope.SINGLETON):  # *는 그 이후를 키워드 전용 인자로 강제하는 표시.
    """클래스 데코레이터. @injectable 또는 @injectable(scope=...) 두 형태를 모두 지원한다."""

    def wrap(target_cls):  # 안쪽에 정의된 함수(클로저). 외부 변수 scope를 캡처해 사용한다.
        register(target_cls, scope)  # 전역 registry에 등록한다.
        return target_cls  # 데코레이터는 보통 변환된 객체를 돌려주지만, 여기서는 원본 클래스를 그대로 돌려준다.

    if cls is None:  # @injectable(scope=...) 형태. 데코레이터 팩토리로 호출된 경우 cls 위치는 None.
        return wrap  # 클래스를 받을 함수(wrap)를 돌려준다. 이후 데코레이터 적용 시 wrap(cls)이 호출된다.
    return wrap(cls)  # @injectable 형태. cls가 직접 들어온 경우 즉시 등록 후 클래스를 돌려준다.