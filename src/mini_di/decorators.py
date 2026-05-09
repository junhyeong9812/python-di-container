from .registry import register
from .scopes import Scope

def injectable(cls=None, *, scope: Scope = Scope.SINGLETON):
    """클래스 데코레이터. @injectable 또는 @injectable(scope=...)"""

    def wrap(target_cls):
        register(target_cls, scope)
        return target_cls

    if cls is None:
        return wrap
    return wrap(cls)