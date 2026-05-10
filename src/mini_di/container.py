import inspect
import typing
from typing import Any

from .registry import get as registry_get
from .scopes import Scope
from .exceptions import NotRegisteredError, MissingTypeHintError

class Container:
    def __init__(self) -> None:
        self._instances: dict[type, Any] = {}

    def resolve(self, cls: type) -> Any:
        meta = registry_get(cls)
        if meta is None:
            raise NotRegisteredError(f"{cls.__name__} is not registered")

        if cls in self._instances:
            return self._instances[cls]

        kwargs = self._resolve_kwargs(cls)
        instance = cls(**kwargs)

        self._instances[cls] = instance
        return instance

    def _resolve_kwargs(self, cls: type) -> dict[str, Any]:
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
            kwargs[name] =self.resolve(dep_type)
        return kwargs
