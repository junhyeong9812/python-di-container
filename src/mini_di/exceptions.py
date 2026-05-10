class DIError(Exception):  # 사용자 정의 예외 베이스. 빌트인 Exception을 상속해 만든 클래스.
    pass  # 본문이 비어있을 때 쓰는 자리채움 문장(no-op).


class NotRegisteredError(DIError):  # DIError를 상속한 구체 예외. registry에 없는 타입을 resolve할 때 발생.
    pass


class CircularDependencyError(DIError):  # 순환 의존성이 검출됐을 때 발생.
    pass


class MissingTypeHintError(DIError):  # __init__ 매개변수에 타입 힌트가 없을 때 발생.
    pass