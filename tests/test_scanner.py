"""scan_package + bootstrap end-to-end (examples.simple_app 사용).

conftest의 autouse fixture가 clear()를 부른 뒤에는 example 모듈이 sys.modules에
이미 캐싱되어 있어 import_module이 재실행을 안 한다 → @injectable 미발동.
각 테스트에서 reload로 해당 모듈들을 강제로 재실행해 등록을 복구한다.
"""

import importlib
import sys
from pathlib import Path

# tests/ 디렉토리에서 실행해도 examples 패키지를 찾을 수 있도록 프로젝트 루트를 sys.path에 추가
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_di import bootstrap, Container


def _reload_examples():
    """clear() 후 @injectable이 다시 실행되도록 example 모듈을 reload."""
    for name in list(sys.modules):
        if name.startswith("examples.simple_app"):
            importlib.reload(sys.modules[name])


def test_bootstrap_returns_container():
    _reload_examples()
    container = bootstrap("examples.simple_app")
    assert isinstance(container, Container)


def test_bootstrap_resolves_service_chain():
    _reload_examples()
    from examples.simple_app.services import UserService

    container = bootstrap("examples.simple_app")
    svc = container.resolve(UserService)
    assert svc.get_user(1) == {"id": 1, "name": "alice"}


def test_bootstrap_eager_creates_singletons_in_advance():
    _reload_examples()
    from examples.simple_app.repositories import UserRepository
    from examples.simple_app.services import UserService

    container = bootstrap("examples.simple_app", eager=True)
    # eager=True면 resolve 호출 전에 이미 캐시에 들어가 있다
    assert UserRepository in container._instances
    assert UserService in container._instances


def test_bootstrap_lazy_does_not_create_in_advance():
    _reload_examples()
    from examples.simple_app.repositories import UserRepository

    container = bootstrap("examples.simple_app", eager=False)
    assert UserRepository not in container._instances  # 아직 생성 안 됨
    container.resolve(UserRepository)
    assert UserRepository in container._instances     # 호출 후 캐시
