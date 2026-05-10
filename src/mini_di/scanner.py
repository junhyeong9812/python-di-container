import importlib  # 모듈을 동적으로(문자열 이름으로) 임포트하기 위한 표준 라이브러리.
import pkgutil  # 패키지 안의 모든 모듈을 순회하기 위한 도구.


def scan_package(package_name: str) -> None:  # 모듈 레벨 함수. 패키지명을 문자열로 받는다.
    package = importlib.import_module(package_name)  # 문자열 이름으로 모듈 객체를 얻는다.
    if not hasattr(package, "__path__"):  # __path__ 속성이 있어야 패키지(폴더). 없으면 단일 모듈이라 더 순회할 게 없음.
        return
    for _, modname, _ in pkgutil.walk_packages(  # 튜플 언패킹. 첫째(finder)와 셋째(ispkg)는 안 쓰므로 _.
        package.__path__,  # 패키지 경로 리스트.
        prefix=f"{package_name}.",  # f-string. 자식 모듈 이름에 붙일 prefix.
    ):
        importlib.import_module(modname)  # 각 하위 모듈을 임포트 → 데코레이터가 실행되어 registry에 등록된다.