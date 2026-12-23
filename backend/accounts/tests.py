from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

User = get_user_model()


class AuthFlowTests(APITestCase):
    def test_signup_login_profile_edit_withdraw(self):
        res = self.client.post('/api/v1/accounts/signup/', {
            'username': 'moi1', 'nickname': '모이', 'email': 'a@a.com',
            'password1': 'test-pass-1234', 'password2': 'test-pass-1234',
        })
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(User.objects.get(username='moi1').nickname, '모이')

        res = self.client.post('/api/v1/accounts/login/', {'username': 'moi1', 'password': 'test-pass-1234'})
        self.assertEqual(res.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {res.data['key']}")

        res = self.client.patch('/api/v1/accounts/user/', {'nickname': '새닉네임', 'bio': '안녕'})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['nickname'], '새닉네임')

        res = self.client.delete('/api/v1/accounts/withdraw/', {'password': 'wrong'})
        self.assertEqual(res.status_code, 400)
        res = self.client.delete('/api/v1/accounts/withdraw/', {'password': 'test-pass-1234'})
        self.assertEqual(res.status_code, 204)
        self.assertFalse(User.objects.filter(username='moi1').exists())

    def test_duplicate_nickname(self):
        User.objects.create_user('a', password='x', nickname='같은이름')
        res = self.client.post('/api/v1/accounts/signup/', {
            'username': 'b', 'nickname': '같은이름', 'email': '',
            'password1': 'test-pass-1234', 'password2': 'test-pass-1234',
        })
        self.assertEqual(res.status_code, 400)


class FixedCostSettingTests(APITestCase):
    """가계부 고정비 카테고리를 사용자가 고름 (12/20 결정). 고르기 전에는 주거·공과금·통신·보험·구독·교육 (12/23)"""
    URL = '/api/v1/accounts/user/'

    def setUp(self):
        from ledger.models import Category
        for code, name in (('telecom', '통신'), ('subscription', '구독'), ('transport', '교통')):
            Category.objects.create(code=code, name=name)
        self.user = User.objects.create_user('fixed', password='x', nickname='고정')
        self.client.force_authenticate(self.user)

    def test_default_then_choose_and_reset(self):
        self.assertEqual(self.client.get(self.URL).data['fixed_cost_codes'], ['education', 'housing', 'subscription', 'telecom'])
        res = self.client.patch(self.URL, {'fixed_cost_codes': ['transport', 'telecom', 'transport']}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['fixed_cost_codes'], ['telecom', 'transport'])
        res = self.client.patch(self.URL, {'fixed_cost_codes': []}, format='json')
        self.assertEqual(res.data['fixed_cost_codes'], [])  # 고정비 없음
        res = self.client.patch(self.URL, {'fixed_cost_codes': None}, format='json')
        self.assertEqual(res.data['fixed_cost_codes'], ['education', 'housing', 'subscription', 'telecom'])  # 기본값으로

    def test_rejects_unknown_codes(self):
        for bad in (['nope'], 'telecom', [1]):
            res = self.client.patch(self.URL, {'fixed_cost_codes': bad}, format='json')
            self.assertEqual(res.status_code, 400, bad)
        self.user.refresh_from_db()
        self.assertIsNone(self.user.fixed_cost_codes)


class FollowTests(APITestCase):
    def setUp(self):
        self.me = User.objects.create_user('me', password='x', nickname='나')
        self.you = User.objects.create_user('you', password='x', nickname='너')
        self.client.force_authenticate(self.me)

    def test_follow_unfollow(self):
        self.assertEqual(self.client.post('/api/v1/profiles/you/follow/').status_code, 201)
        self.assertEqual(self.client.post('/api/v1/profiles/you/follow/').status_code, 409)
        self.assertEqual(self.client.post('/api/v1/profiles/me/follow/').status_code, 400)
        self.assertTrue(self.client.get('/api/v1/profiles/you/').data['is_following'])
        self.assertEqual(self.client.delete('/api/v1/profiles/you/follow/').status_code, 204)

    def test_signup_without_email(self):
        res = self.client.post('/api/v1/accounts/signup/', {
            'username': 'noemail', 'nickname': '메일없음', 'email': '',
            'password1': 'test-pass-1234', 'password2': 'test-pass-1234',
        })
        self.assertEqual(res.status_code, 201, res.data)


class WithdrawHandOverTests(APITestCase):
    """방장이 탈퇴하면 챌린지는 남고 가장 먼저 들어온 멤버가 방장이 됨"""

    def test_hand_over_on_withdraw(self):
        from challenges.models import Challenge, ChallengePost, Membership

        owner = get_user_model().objects.create_user('owner2', password='owner-pass-123', nickname='방장2')
        first = get_user_model().objects.create_user('first', password='x', nickname='첫멤버')
        second = get_user_model().objects.create_user('second', password='x', nickname='둘째')
        shared = Challenge.objects.create(creator=owner, title='함께', what='x', start_on='2026-12-01', end_on='2026-12-31')
        alone = Challenge.objects.create(creator=owner, title='혼자', what='x', start_on='2026-12-01', end_on='2026-12-31')
        for user in (owner, first, second):
            Membership.objects.create(challenge=shared, user=user)
        Membership.objects.create(challenge=alone, user=owner)
        ChallengePost.objects.create(challenge=shared, author=second, title='인증', content='x')

        self.client.force_authenticate(owner)
        res = self.client.delete('/api/v1/accounts/withdraw/', {'password': 'owner-pass-123'}, format='json')
        self.assertEqual(res.status_code, 204)
        shared.refresh_from_db()
        self.assertEqual(shared.creator, first)
        self.assertEqual(shared.memberships.count(), 2)
        self.assertEqual(shared.posts.count(), 1)
        self.assertFalse(Challenge.objects.filter(pk=alone.pk).exists())


class AvailabilityTests(APITestCase):
    """가입 전 아이디·닉네임 중복 확인 (로그인 없이)"""
    URL = '/api/v1/accounts/availability/'

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        User.objects.create_user('taken', password='x', nickname='있는닉')

    def test_username_and_nickname(self):
        res = self.client.get(self.URL, {'username': 'TAKEN', 'nickname': '새닉'})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['username']['available'], False)  # 대소문자만 달라도 사용 중
        self.assertEqual(res.data['username']['message'], '이미 사용 중인 아이디예요.')
        self.assertEqual(res.data['nickname'], {'available': True, 'message': '사용할 수 있는 닉네임이에요.'})
        self.assertTrue(self.client.get(self.URL, {'username': 'fresh_1'}).data['username']['available'])
        self.assertFalse(self.client.get(self.URL, {'username': 'a b'}).data['username']['available'])  # 형식
        self.assertFalse(self.client.get(self.URL, {'nickname': '있는닉'}).data['nickname']['available'])
        self.assertNotIn('nickname', self.client.get(self.URL, {'username': 'x1'}).data)
        self.assertEqual(self.client.get(self.URL).status_code, 400)

    def test_username_rejects_hangul(self):
        """중복 확인과 가입 모두 한글 아이디를 받지 않음. 이미 있는 한글 아이디는 그대로 로그인됨"""
        message = '아이디는 영문, 숫자와 @ . + - _ 만 쓸 수 있어요.'
        for name in ('한글아이디', 'moi한글', 'ㅁㅁ', 'ａｂｃ'):
            body = {'username': name, 'nickname': '새닉', 'email': '', 'password1': 'moi-test-pass-1',
                    'password2': 'moi-test-pass-1'}
            self.assertEqual(self.client.get(self.URL, {'username': name}).data['username'],
                             {'available': False, 'message': message})
            res = self.client.post('/api/v1/accounts/signup/', body)
            self.assertEqual((res.status_code, res.data['username']), (400, [message]))
        self.assertFalse(User.objects.filter(nickname='새닉').exists())
        self.assertTrue(self.client.get(self.URL, {'username': 'Gumi0201'}).data['username']['available'])
        User.objects.create_user('예전아이디', password='moi-test-pass-1', nickname='예전')
        res = self.client.post('/api/v1/accounts/login/', {'username': '예전아이디', 'password': 'moi-test-pass-1'})
        self.assertEqual(res.status_code, 200)

    def test_throttled_by_ip(self):
        from unittest import mock

        from common.throttles import AvailabilityThrottle
        with mock.patch.object(AvailabilityThrottle, 'THROTTLE_RATES', {'availability': '2/hour'}):
            self.check_throttle()

    def check_throttle(self):
        for _ in range(2):
            self.assertEqual(self.client.get(self.URL, {'username': 'a1'}).status_code, 200)
        self.assertEqual(self.client.get(self.URL, {'username': 'a1'}).status_code, 429)


class AuthHardeningTests(APITestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        get_user_model().objects.create_user('locked', password='right-pass-123', nickname='잠금', email='l@example.com')

    def test_login_attempts_limited(self):
        url = '/api/v1/accounts/login/'
        codes = [self.client.post(url, {'username': 'locked', 'password': 'wrong'}).status_code for _ in range(6)]
        self.assertEqual(codes[:5], [400] * 5)
        self.assertEqual(codes[5], 429)  # 같은 IP + 같은 아이디 6번째 시도
        # 다른 아이디는 아직 시도 가능
        self.assertEqual(self.client.post(url, {'username': 'other', 'password': 'x'}).status_code, 400)

    def test_password_change_rejects_same_password(self):
        user = User.objects.create_user('pw', password='old-pass-1234', nickname='비번')
        self.client.force_authenticate(user)
        url = '/api/v1/accounts/password/change/'
        same = {'old_password': 'old-pass-1234', 'new_password1': 'old-pass-1234', 'new_password2': 'old-pass-1234'}
        res = self.client.post(url, same)
        self.assertEqual(res.status_code, 400)
        self.assertEqual(str(res.data['new_password1'][0]), '지금 비밀번호와 다른 비밀번호로 정해 주세요.')
        new = {'old_password': 'old-pass-1234', 'new_password1': 'new-pass-5678', 'new_password2': 'new-pass-5678'}
        # 현재 비밀번호가 틀리거나 없으면 바꾸지 않음 (로그인 토큰만으로는 바꿀 수 없게)
        res = self.client.post(url, {**new, 'old_password': 'wrong-pass'})
        self.assertEqual((res.status_code, str(res.data['old_password'][0])), (400, '현재 비밀번호가 맞지 않아요.'))
        self.assertEqual(self.client.post(url, {k: v for k, v in new.items() if k != 'old_password'}).status_code, 400)
        user.refresh_from_db()
        self.assertTrue(user.check_password('old-pass-1234'))
        self.assertEqual(self.client.post(url, new).status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password('new-pass-5678'))

    def test_password_change_logs_out_other_devices(self):
        def me(key):
            return self.client.get('/api/v1/accounts/user/', HTTP_AUTHORIZATION=f'Token {key}').status_code

        old = self.client.post('/api/v1/accounts/login/', {'username': 'locked', 'password': 'right-pass-123'}).data['key']
        url = '/api/v1/accounts/password/change/'
        body = {'old_password': 'wrong', 'new_password1': 'new-pass-5678', 'new_password2': 'new-pass-5678'}
        self.assertEqual(self.client.post(url, body, HTTP_AUTHORIZATION=f'Token {old}').status_code, 400)
        self.assertEqual(me(old), 200)  # 바꾸지 못했으면 로그인은 그대로
        res = self.client.post(url, {**body, 'old_password': 'right-pass-123'}, HTTP_AUTHORIZATION=f'Token {old}')
        self.assertEqual(res.status_code, 200)
        self.assertEqual((me(old), me(res.data['key'])), (401, 200))  # 다른 기기는 로그아웃, 바꾼 기기는 이어서 씀

    def test_password_change_attempts_limited(self):
        self.client.force_authenticate(User.objects.get(username='locked'))
        body = {'old_password': 'wrong', 'new_password1': 'new-pass-5678', 'new_password2': 'new-pass-5678'}
        codes = [self.client.post('/api/v1/accounts/password/change/', body).status_code for _ in range(6)]
        self.assertEqual(codes, [400] * 5 + [429])

    def test_password_check_before_withdraw(self):
        from django.core.cache import cache
        url = '/api/v1/accounts/password/check/'
        self.assertEqual(self.client.post(url, {'password': 'right-pass-123'}).status_code, 401)
        self.client.force_authenticate(User.objects.get(username='locked'))
        self.assertEqual(self.client.post(url, {'password': 'right-pass-123'}).status_code, 204)
        res = self.client.post(url, {'password': 'wrong'})
        self.assertEqual((res.status_code, str(res.data['password'][0])), (400, '비밀번호가 맞지 않아요.'))
        self.assertEqual(self.client.post(url, {}).status_code, 400)
        self.assertEqual(self.client.post(url, {'password': ['a']}, format='json').status_code, 400)
        self.assertTrue(User.objects.filter(username='locked').exists())  # 확인만 하고 지우지 않음
        cache.clear()
        codes = [self.client.post(url, {'password': 'wrong'}).status_code for _ in range(6)]
        self.assertEqual(codes, [400] * 5 + [429])

    def test_password_reset_and_email_routes_closed(self):
        for path in ['accounts/password/reset/', 'accounts/password/reset/confirm/',
                     'accounts/signup/resend-email/', 'accounts/signup/verify-email/']:
            res = self.client.post(f'/api/v1/{path}', {'email': 'l@example.com'})
            self.assertEqual(res.status_code, 404, path)


class AvatarTests(APITestCase):
    """프로필 사진: 256px JPEG로 다시 저장, 바꾸면 옛 파일 삭제, 지우기·탈퇴하면 파일 삭제"""
    URL = '/api/v1/accounts/avatar/'

    def setUp(self):
        import shutil
        import tempfile

        from django.test import override_settings
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=self.media)
        override.enable()
        self.addCleanup(override.disable)
        self.user = User.objects.create_user('pic', password='x', nickname='사진')
        self.client.force_authenticate(self.user)

    def image(self, fmt='PNG', size=(600, 300), name='a.png'):
        import io

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        buf = io.BytesIO()
        Image.new('RGB', size, (200, 30, 30)).save(buf, fmt)
        return SimpleUploadedFile(name, buf.getvalue())

    def stored(self):
        import os
        folder = os.path.join(self.media, 'avatars')
        return sorted(os.listdir(folder)) if os.path.isdir(folder) else []

    def test_upload_replace_delete(self):
        from PIL import Image
        res = self.client.put(self.URL, {'avatar': self.image()}, format='multipart')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(res.data['avatar'].startswith('http://testserver/media/avatars/'))
        self.user.refresh_from_db()
        with Image.open(self.user.avatar.path) as saved:
            self.assertEqual((saved.format, saved.size), ('JPEG', (256, 256)))
        first = self.stored()
        self.assertEqual(len(first), 1)
        # 다른 사람 화면에서도 보임
        self.assertTrue(self.client.get('/api/v1/profiles/pic/').data['avatar'].endswith(first[0]))
        self.client.put(self.URL, {'avatar': self.image('JPEG', name='b.jpg')}, format='multipart')
        self.assertEqual(len(self.stored()), 1)
        self.assertNotEqual(self.stored(), first)  # 옛 파일은 지움
        self.assertEqual(self.client.delete(self.URL).status_code, 204)
        self.assertEqual(self.stored(), [])
        self.assertEqual(self.client.get('/api/v1/accounts/user/').data['avatar'], '')

    def test_rejects_non_images_and_other_formats(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        bad = SimpleUploadedFile('x.png', b'not an image')
        self.assertEqual(self.client.put(self.URL, {'avatar': bad}, format='multipart').status_code, 400)
        gif = self.client.put(self.URL, {'avatar': self.image('GIF', name='x.gif')}, format='multipart')
        self.assertEqual(gif.data['avatar'], ['JPG, PNG, WEBP 사진만 올릴 수 있어요.'])
        self.assertEqual(self.client.put(self.URL, {}, format='multipart').status_code, 400)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.put(self.URL, {'avatar': self.image()}, format='multipart').status_code, 401)

    def test_withdraw_deletes_file(self):
        self.client.put(self.URL, {'avatar': self.image()}, format='multipart')
        self.assertEqual(len(self.stored()), 1)
        self.assertEqual(self.client.delete('/api/v1/accounts/withdraw/', {'password': 'x'}).status_code, 204)
        self.assertEqual(self.stored(), [])


class IdleTokenTests(APITestCase):
    """오래 쓰지 않은 토큰은 만료되고, 쓰는 동안에는 이어짐"""
    ME = '/api/v1/accounts/user/'
    BODY = {'username': 'idle', 'password': 'test-pass-1234'}

    def setUp(self):
        from django.core.cache import cache
        cache.clear()  # 로그인 횟수 제한이 다른 테스트에서 이어지지 않게
        self.user = User.objects.create_user('idle', password='test-pass-1234', nickname='쉼')

    def login(self):
        key = self.client.post('/api/v1/accounts/login/', self.BODY).data['key']
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {key}')
        return key

    def used(self, **ago):
        from datetime import timedelta
        from django.utils import timezone
        User.objects.filter(pk=self.user.pk).update(token_used_at=timezone.now() - timedelta(**ago))

    def test_expires_when_idle_and_login_gives_new_key(self):
        from rest_framework.authtoken.models import Token
        old = self.login()
        self.used(minutes=36)
        res = self.client.get(self.ME)
        self.assertEqual(res.status_code, 401)
        self.assertFalse(Token.objects.filter(key=old).exists())
        self.client.credentials()
        self.assertNotEqual(self.login(), old)
        self.assertEqual(self.client.get(self.ME).status_code, 200)

    def test_login_does_not_revive_expired_token(self):
        old = self.login()
        self.used(minutes=36)
        self.client.credentials()  # 만료된 토큰을 보내지 않고 바로 다시 로그인
        self.assertNotEqual(self.login(), old)

    def test_use_extends_and_second_login_keeps_key(self):
        from datetime import timedelta
        from django.utils import timezone
        key = self.login()
        self.used(minutes=30)
        self.assertEqual(self.client.get(self.ME).status_code, 200)
        self.user.refresh_from_db()
        self.assertLess(timezone.now() - self.user.token_used_at, timedelta(minutes=1))
        self.client.credentials()
        self.assertEqual(self.login(), key)  # 다른 탭·기기에서 로그인해도 쓰던 쪽이 끊기지 않음

    def test_old_token_without_record_uses_created_time(self):
        from datetime import timedelta
        from django.utils import timezone
        from rest_framework.authtoken.models import Token
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')
        self.assertEqual(self.client.get(self.ME).status_code, 200)
        User.objects.filter(pk=self.user.pk).update(token_used_at=None)
        Token.objects.filter(pk=token.pk).update(created=timezone.now() - timedelta(days=3))
        self.assertEqual(self.client.get(self.ME).status_code, 401)
