"""가입 아이디 형식: 한글 없이 영문·숫자와 @ . + - _ (프로필 주소에 들어가고, 한/영 상태에 따라 로그인이 막히지 않게)"""
from django.core.validators import RegexValidator

# settings 의 ACCOUNT_USERNAME_VALIDATORS 로 가입과 중복 확인에 함께 씀. 화면은 frontend/src/utils/limits.js 의 USERNAME_RULE
username_validators = [
    RegexValidator(r'^[A-Za-z0-9@.+_-]+\Z', '아이디는 영문, 숫자와 @ . + - _ 만 쓸 수 있어요.'),
]
