from enum import Enum  # 표준 라이브러리. 열거형 정의용 베이스 클래스.


class Scope(Enum):  # Enum을 상속한 열거형 클래스. 멤버는 클래스 본문에서 클래스 변수처럼 정의한다.
    SINGLETON = "singleton"  # Enum 멤버. 클래스 변수처럼 보이지만 자동으로 Scope 인스턴스가 된다.
    PROTOTYPE = "prototype"  # Scope.PROTOTYPE.value 는 "prototype" 문자열을 돌려준다.