from mini_di import injectable

@injectable
class UserRepository:

    def find(self, user_id: int) -> dict:
        return {'user_id': user_id, "name": "alice"}