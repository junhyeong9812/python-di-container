import inspect
import typing
from typing import Any

from .registry import get as registry_get, all_components
from .scopes import Scope
from .exceptions import NotRegisteredError, MissingTypeHintError, CircularDependencyError

class Container:
    def __init__(self) -> None:
        self._instances: dict[type, Any] = {}

    def resolve(self, cls: type) -> Any:
        return self._resolve(cls, _path=[])

    def _resolve(self, cls:type, _path: list[type]) -> Any:
        if cls in _path:
            cycle = _path[_path.index(cls):] + [cls]
            raise CircularDependencyError(
                "->".join(c.__name__ for c in cycle)
            )

        meta = registry_get(cls)
        if meta is None:
            raise NotRegisteredError(f"{cls.__name__} is not registered")

        if meta.scope == Scope.SINGLET and cls in self._instances:
            return self._instances[cls]

        kwargs = self._resolve_kwargs(cls, _path)
        instance = cls(**kwargs)

        if meta.scope == Scope.SINGLETON:
            self._instances[cls] = instance
        return instance

    def _resolve_kwargs(self, cls: type, _path: list[type]) -> dict[str, Any]:
        if cls.__init__ is object.__init__:  # __init__ 미정의 시 object의 것이 상속됨. 이 경우 인자 없음.
            return {}

        sig = inspect.signature(cls.__init__)
        try:
            hints = typing.get_type_hints(cls.__init__)
        except NameError:
            hits = {}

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
            kwargs[name] =self._resolve(dep_type, _path + [cls])
        return kwargs

    def topological_order(self) -> list[type]:
        deps: dict[type, set[type]] = {}
        for cls in all_components():
            deps[cls] = self._direct_dependencies(cls)

        in_degree: dict[type, int] = {cls: 0 for cls in deps}
        for cls, ds in deps.items():
            for d in ds:
                if d in in_degree:
                    in_degree[cls] += 1

        queue = [cls for cls, deg in in_degree.items() if deg == 0]
        order: list[type] = []
        while queue:
            cls = queue.pop(0)
            order.append(cls)
            for other, ds in deps.items():
                if cls in ds and other not in order and other not in queue:
                    in_degree[other] -= 1
                    if in_degree[other] == 0:
                        queue.append(other)

        if len(order) != len(deps):
            remaining = set(deps) - set(order)
            raise CircularDependencyError(
                "cycle among: " + ", ".join(c.__name__ for c in remaining)
            )
        return order

    def _direct_dependencies(self, cls: type) -> set[type]:
        if cls.__init__ is object.__init__:
            return set()
        try:
            hints = typing.get_type_hints(cls.__init__)
        except NameError:
            return set()
        return {t for name, t in hints.items() if name != "return" and isinstance(t, type)}

def bootstrap(package_name: str, *, eager:bool = True) -> Container:
    from .scanner import scan_package

    scan_package(package_name)
    container = Container()
    order = container.topological_order()
    if eager:
        for cls in order:
            meta = registry_get(cls)
            if meta is not None and meta.scope == Scope.SINGLETON:
                container.resolve(cls)
    return container