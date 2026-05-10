from mini_di import injectable
from .repositories import UseRepository

@injectable
class UserService:

    def __init__(self, repo: UserRepository) -> None:
        self.repo = repo

    def get_user(self, user_id: int) -> dict:
        return self.repo.get_user(user_id)