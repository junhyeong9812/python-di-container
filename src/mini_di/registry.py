from dataclasses import dataclass

from .scopes import Scope

@dataclass(frozen=True)
class ComponentMeta:
    cls: type
    scope: Scope

_registry: dict[type, ComponentMeta] = {}

def register(cls: type, scope: Scope) -> None:
    _registry[cls] = ComponentMeta(cls=cls, scope=scope)

def get(cls: type) -> ComponentMeta | None:
    return _registry.get(cls)

def all_components() -> list[type]:
    return list(_registry.keys())