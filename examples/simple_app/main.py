from mini_di import bootstrap  # 부트스트랩 진입점.
from .services import UserService  # 상대 임포트. -m으로 실행해야 정상 동작.


def main() -> None:  # 모듈 레벨 함수.
    container = bootstrap("examples.simple_app")  # 패키지를 스캔하고 컨테이너를 반환.
    service = container.resolve(UserService)  # 타입 키로 인스턴스를 요청.
    print(service.get_user(1))  # 출력: {'id': 1, 'name': 'alice'}


if __name__ == "__main__":  # 모듈이 스크립트로 실행됐을 때만 True. 다른 모듈에서 import되면 False.
    main()