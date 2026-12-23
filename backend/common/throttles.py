from rest_framework.throttling import SimpleRateThrottle, UserRateThrottle


class AIThrottle(UserRateThrottle):
    """가계부 MBTI 분석처럼 AI를 부르는 API의 사용자별 호출 제한 (DEFAULT_THROTTLE_RATES['ai'])"""
    scope = 'ai'


class AIWriteThrottle(UserRateThrottle):
    """모임 글 쓰기·수정 (쓸 때마다 AI가 관련성을 판단) — 읽기는 제한하지 않음"""
    scope = 'ai_relevance'

    def allow_request(self, request, view):
        if request.method not in ('POST', 'PUT', 'PATCH'):
            return True
        return super().allow_request(request, view)


class LoginThrottle(SimpleRateThrottle):
    """같은 IP에서 같은 아이디로 비밀번호를 계속 바꿔 넣는 시도를 막음"""
    scope = 'login'

    def get_cache_key(self, request, view):
        username = str(request.data.get('username', '')).strip().lower()
        return self.cache_format % {'scope': self.scope, 'ident': f'{self.get_ident(request)}:{username}'}


class LoginIPThrottle(SimpleRateThrottle):
    """같은 IP에서 여러 아이디를 돌려 가며 시도하는 것을 막음"""
    scope = 'login_ip'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}


class AvailabilityThrottle(SimpleRateThrottle):
    """가입 화면의 아이디·닉네임 중복 확인: 같은 IP에서 아이디 목록을 훑어보지 못하게 제한"""
    scope = 'availability'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}


class NearbyThrottle(SimpleRateThrottle):
    """주변 절약 판매처 추천: 로그인 없이 쓰므로 같은 IP로 제한"""
    scope = 'nearby'

    def get_cache_key(self, request, view):
        return self.cache_format % {'scope': self.scope, 'ident': self.get_ident(request)}


class PasswordCheckThrottle(UserRateThrottle):
    """탈퇴 전 비밀번호 확인: 로그인된 화면에서 비밀번호를 계속 바꿔 넣는 시도를 막음"""
    scope = 'password_check'


class CoachThrottle(UserRateThrottle):
    """AI 챌린지 추천: 추천 한 번에 AI 를 여러 번 부르므로 따로 제한"""
    scope = 'coach'
