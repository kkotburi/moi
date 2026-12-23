"""12/22 코드리뷰에서 찾은 문제의 재발 방지"""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from challenges.models import Challenge


class ReviewFixTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        users = get_user_model().objects
        self.owner = users.create_user('owner', password='pw-owner-123', nickname='주인')
        self.other = users.create_user('other', password='pw-other-123', nickname='남')

    def test_not_a_number_is_400(self):
        self.client.force_authenticate(self.owner)
        for path in ('challenges/?category=abc', 'expenses/?category=abc', 'products/?kind=abc'):
            self.assertEqual(self.client.get(f'/api/v1/{path}').status_code, 400, path)
        self.assertEqual(self.client.get('/api/v1/shops/', {'max_price': '²'}).status_code, 200)

    def test_solo_challenge_is_owner_only(self):
        today = timezone.localdate()
        solo = Challenge.objects.create(creator=self.owner, title='혼자', what='x', start_on=today, end_on=today,
                                        is_solo=True)
        url = f'/api/v1/challenges/{solo.pk}/'
        for user, expected in ((None, 404), (self.other, 404), (self.owner, 200)):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get(url).status_code, expected)

    def test_withdraw_password_attempts_are_limited(self):
        self.client.force_authenticate(self.owner)
        codes = [self.client.delete('/api/v1/accounts/withdraw/', {'password': 'x'}).status_code for _ in range(6)]
        self.assertEqual(codes[-1], 429)

    def test_forged_ip_does_not_bypass_login_limit(self):
        codes = [self.client.post('/api/v1/accounts/login/', {'username': 'owner', 'password': 'x'},
                                  HTTP_X_FORWARDED_FOR=f'10.0.0.{i}').status_code for i in range(6)]
        self.assertEqual(codes[-1], 429)
