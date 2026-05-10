from mini_di import injectable  # 패키지 mini_di의 공개 API에서 injectable을 가져온다.


@injectable  # 클래스 데코레이터. 모듈 임포트 시점에 실행되어 registry에 등록된다.
class UserRepository:  # 의존성 없는 일반 클래스.

    def find(self, user_id: int) -> dict:  # 인스턴스 메서드.
        return {"id": user_id, "name": "alice"}  # dict 리터럴.