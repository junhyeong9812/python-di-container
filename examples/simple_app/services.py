from mini_di import injectable
from .repositories import UserRepository  # 같은 패키지 안의 repositories 모듈에서 클래스를 가져온다.


@injectable
class UserService:

    def __init__(self, repo: UserRepository) -> None:  # __init__ 매개변수의 타입 힌트를 컨테이너가 보고 주입한다.
        self.repo = repo  # 인스턴스 속성으로 저장.

    def get_user(self, user_id: int) -> dict:  # 일반 인스턴스 메서드.
        return self.repo.find(user_id)