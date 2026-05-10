"""resolve 기본 동작: 의존성 자동 주입, 미등록/타입힌트 누락 에러."""

import pytest

from mini_di import injectable, Container, NotRegisteredError, MissingTypeHintError


def test_resolve_no_deps():
    @injectable
    class A:
        def hello(self): return "a"

    inst = Container().resolve(A)
    assert isinstance(inst, A)
    assert inst.hello() == "a"


def test_resolve_with_dep_injection():
    @injectable
    class Repo:
        def fetch(self): return "data"

    @injectable
    class Service:
        def __init__(self, repo: Repo):
            self.repo = repo

    svc = Container().resolve(Service)
    assert isinstance(svc.repo, Repo)
    assert svc.repo.fetch() == "data"


def test_resolve_2_depth_chain():
    @injectable
    class A: ...

    @injectable
    class B:
        def __init__(self, a: A):
            self.a = a

    @injectable
    class C:
        def __init__(self, b: B):
            self.b = b

    c = Container().resolve(C)
    assert isinstance(c.b, B)
    assert isinstance(c.b.a, A)


def test_not_registered_raises():
    class NotRegistered: ...

    with pytest.raises(NotRegisteredError):
        Container().resolve(NotRegistered)


def test_missing_type_hint_raises():
    @injectable
    class Bad:
        def __init__(self, x):  # 타입 힌트 없음, default도 없음
            self.x = x

    with pytest.raises(MissingTypeHintError):
        Container().resolve(Bad)


def test_missing_type_hint_with_default_is_ok():
    @injectable
    class Defaulted:
        def __init__(self, x=10):  # 타입힌트 없지만 default 있음 → 허용
            self.x = x

    inst = Container().resolve(Defaulted)
    assert inst.x == 10
