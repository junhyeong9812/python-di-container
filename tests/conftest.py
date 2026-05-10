"""모든 테스트 전후로 전역 registry를 초기화한다 (테스트 격리)."""

import pytest

from mini_di.registry import clear


@pytest.fixture(autouse=True)
def reset_registry():
    clear()
    yield
    clear()
