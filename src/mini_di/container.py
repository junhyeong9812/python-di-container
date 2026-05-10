import inspect  # 함수/클래스 시그니처 조회용 표준 라이브러리.
import typing  # get_type_hints 사용을 위해.
from typing import Any  # "임의의 타입"을 나타내는 표시.

from .registry import get as registry_get, all_components  # as로 별칭. 인스턴스 메서드 self.get 등과 헷갈리지 않게.
from .scopes import Scope
from .exceptions import (
    NotRegisteredError,
    MissingTypeHintError,
    CircularDependencyError,  # 새로 import.
)

class Container:  # 인스턴스 생성과 캐싱을 담당하는 클래스.

    def __init__(self) -> None:  # 더블 언더스코어 메서드. 인스턴스 생성 시 자동 호출되는 초기화자.
        self._instances: dict[type, Any] = {}  # 인스턴스 속성. self.를 통해 인스턴스에 묶인 변수.

    def resolve(self, cls: type) -> Any:  # 공개 진입 메서드. 시그니처는 그대로.
        return self._resolve(cls, _path=[])  # 내부 헬퍼에 빈 경로 리스트를 넘겨 위임.

    def _resolve(self, cls: type, _path: list[type]) -> Any:
        if cls in _path:
            cycle = _path[_path.index(cls):] + [cls]
            raise CircularDependencyError(
                " -> ".join(c.__name__ for c in cycle)
            )

        meta = registry_get(cls)
        if meta is None:
            raise NotRegisteredError(f"{cls.__name__} is not registered")

        if meta.scope == Scope.SINGLETON and cls in self._instances:  # 변경: SINGLETON일 때만 캐시 히트 검사.
            return self._instances[cls]

        kwargs = self._resolve_kwargs(cls, _path)
        instance = cls(**kwargs)

        if meta.scope == Scope.SINGLETON:  # 변경: SINGLETON일 때만 캐시에 저장. PROTOTYPE은 저장 안 함.
            self._instances[cls] = instance
        return instance

    def _resolve_kwargs(self, cls: type, _path: list[type]) -> dict[str, Any]:  # _path 매개변수 추가.
        if cls.__init__ is object.__init__:
            return {}

        sig = inspect.signature(cls.__init__)
        try:
            hints = typing.get_type_hints(cls.__init__)
        except NameError:
            hints = {}

        kwargs: dict[str, Any] = {}
        for name, param in sig.parameters.items():
            if name == "self":
                continue
            if name not in hints:
                if param.default is inspect.Parameter.empty:
                    raise MissingTypeHintError(
                        f"{cls.__name__}.__init__ parameter '{name}' has no type hint"
                    )
                continue
            dep_type = hints[name]
            kwargs[name] = self._resolve(dep_type, _path + [cls])  # 새 list로 복사하며 cls를 끝에 추가.
        return kwargs

    def topological_order(self) -> list[type]:  # 인스턴스 메서드. 의존성 그래프 위상 순서를 반환.
        deps: dict[type, set[type]] = {}  # 클래스 → 그 클래스가 의존하는 클래스들의 set.
        for cls in all_components():  # 등록된 모든 클래스를 순회.
            deps[cls] = self._direct_dependencies(cls)  # 직접 의존성을 계산.

        in_degree: dict[type, int] = {cls: 0 for cls in deps}  # dict comprehension. 각 클래스의 진입 차수 초기화.
        for cls, ds in deps.items():  # 그래프 순회.
            for d in ds:  # cls는 d에 의존 → 의존성이 채워진 다음에야 cls를 만들 수 있음.
                if d in in_degree:  # 등록된 클래스들 사이의 엣지만 카운트. 외부 타입은 무시.
                    in_degree[cls] += 1  # cls의 진입 차수 +1.

        queue = [cls for cls, deg in in_degree.items() if deg == 0]  # list comprehension. 진입 차수 0인 노드.
        order: list[type] = []
        while queue:  # while 루프. queue가 비면 종료.
            cls = queue.pop(0)  # 리스트 앞쪽에서 꺼냄. (간단한 큐, 학습용으로는 충분.)
            order.append(cls)
            for other, ds in deps.items():  # cls를 의존하는 다른 노드들의 진입 차수를 감소시킨다.
                if cls in ds and other not in order and other not in queue:
                    in_degree[other] -= 1
                    if in_degree[other] == 0:
                        queue.append(other)

        if len(order) != len(deps):  # 모든 노드를 처리하지 못했다 → 사이클 존재.
            remaining = set(deps) - set(order)
            raise CircularDependencyError(
                "cycle among: " + ", ".join(c.__name__ for c in remaining)
            )
        return order

    def _direct_dependencies(self, cls: type) -> set[type]:  # 한 클래스의 직접 의존성 집합을 반환.
        if cls.__init__ is object.__init__:  # __init__ 미정의 → 의존성 없음.
            return set()
        try:
            hints = typing.get_type_hints(cls.__init__)
        except NameError:
            return set()
        # set comprehension. return 키는 반환 타입 힌트라 제외, 실제 클래스 객체만 모은다.
        return {t for name, t in hints.items() if name != "return" and isinstance(t, type)}

def bootstrap(package_name: str, *, eager: bool = True) -> Container:  # 모듈 레벨 함수. *는 키워드 전용 인자 강제.
    from .scanner import scan_package  # 함수 안 import. container ↔ scanner 간 순환 임포트 방지 차원.

    scan_package(package_name)  # 패키지 트리 임포트 → @injectable 자동 실행 → registry 채워짐.
    container = Container()  # 컨테이너 인스턴스 생성.
    order = container.topological_order()  # 인스턴스화 순서 결정. 이 단계에서 사이클이 검출된다.
    if eager:
        for cls in order:  # 순서대로 모든 SINGLETON을 즉시 생성한다.
            meta = registry_get(cls)
            if meta is not None and meta.scope == Scope.SINGLETON:  # PROTOTYPE은 매번 생성이라 eager가 의미 없다.
                container.resolve(cls)
    return container