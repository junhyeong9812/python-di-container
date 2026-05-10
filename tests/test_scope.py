"""SINGLETON과 PROTOTYPE 스코프 동작 차이."""

from mini_di import injectable, Container, Scope


def test_singleton_returns_same_instance():
    @injectable
    class Singleton: ...

    c = Container()
    a = c.resolve(Singleton)
    b = c.resolve(Singleton)
    assert a is b


def test_prototype_returns_new_instance():
    @injectable(scope=Scope.PROTOTYPE)
    class Prototype: ...

    c = Container()
    a = c.resolve(Prototype)
    b = c.resolve(Prototype)
    assert a is not b


def test_singleton_dep_in_two_consumers_is_shared():
    @injectable
    class Repo: ...

    @injectable
    class A:
        def __init__(self, repo: Repo):
            self.repo = repo

    @injectable
    class B:
        def __init__(self, repo: Repo):
            self.repo = repo

    c = Container()
    a = c.resolve(A)
    b = c.resolve(B)
    assert a.repo is b.repo  # 같은 싱글톤 인스턴스 공유


def test_default_scope_is_singleton():
    @injectable
    class Default: ...

    c = Container()
    assert c.resolve(Default) is c.resolve(Default)
