"""순환 의존성 검출 — resolve 시점, topological_order 시점, self-loop.

forward ref(`"B"`)가 함수 안 로컬 스코프에서 안 풀리는 문제를 피하기 위해
사이클 테스트용 클래스는 모듈 레벨에 정의하고, 각 테스트에서 명시적으로 등록한다.
"""

import pytest

from mini_di import Container, CircularDependencyError, Scope
from mini_di.registry import register


# --- 모듈 레벨 클래스 (forward ref가 모듈 globals에서 해석되도록) ---


class _Selfie:
    def __init__(self, me: "_Selfie"):
        self.me = me


class _A:
    def __init__(self, b: "_B"):
        self.b = b


class _B:
    def __init__(self, a: _A):
        self.a = a


class _LinearA: ...


class _LinearB:
    def __init__(self, a: _LinearA):
        self.a = a


class _LinearC:
    def __init__(self, a: _LinearA, b: _LinearB):
        self.a, self.b = a, b


# --- 테스트 ---


def test_self_loop_detected():
    register(_Selfie, Scope.SINGLETON)
    with pytest.raises(CircularDependencyError):
        Container().resolve(_Selfie)


def test_two_class_cycle_detected_via_resolve():
    register(_A, Scope.SINGLETON)
    register(_B, Scope.SINGLETON)
    with pytest.raises(CircularDependencyError) as exc_info:
        Container().resolve(_A)
    msg = str(exc_info.value)
    assert "_A" in msg and "_B" in msg


def test_topological_order_detects_cycle():
    register(_A, Scope.SINGLETON)
    register(_B, Scope.SINGLETON)
    with pytest.raises(CircularDependencyError):
        Container().topological_order()


def test_topological_order_normal_path():
    register(_LinearA, Scope.SINGLETON)
    register(_LinearB, Scope.SINGLETON)
    register(_LinearC, Scope.SINGLETON)

    order = Container().topological_order()
    assert order.index(_LinearA) < order.index(_LinearB)
    assert order.index(_LinearA) < order.index(_LinearC)
    assert order.index(_LinearB) < order.index(_LinearC)
