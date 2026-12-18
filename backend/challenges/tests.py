from unittest import mock

from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework.test import APITestCase

from common.ai import AIUnavailable

User = get_user_model()

CHALLENGE = {
    'title': '커피 줄이기', 'what': '카페 음료', 'start_on': '2026-12-01', 'end_on': '2027-06-30',
    'target_amount': 30000, 'target_text': '주 2회 이하', 'max_members': 2,
}


class ChallengeTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user('owner', password='x', nickname='방장')
        self.member = User.objects.create_user('member', password='x', nickname='멤버')
        self.guest = User.objects.create_user('guest', password='x', nickname='손님')
        self.client.force_authenticate(self.owner)
        res = self.client.post('/api/v1/challenges/', CHALLENGE, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.cid = res.data['id']

    def test_join_rules(self):
        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.post(f'/api/v1/challenges/{self.cid}/members/').status_code, 201)
        self.assertEqual(self.client.post(f'/api/v1/challenges/{self.cid}/members/').status_code, 409)
        self.client.force_authenticate(self.guest)
        self.assertEqual(self.client.post(f'/api/v1/challenges/{self.cid}/members/').status_code, 400)  # 정원 2명

    def test_post_requires_membership_and_ai_judges(self):
        url = f'/api/v1/challenges/{self.cid}/posts/'
        self.client.force_authenticate(self.guest)
        self.assertEqual(self.client.post(url, {'title': 't', 'content': 'c'}).status_code, 403)

        self.client.force_authenticate(self.owner)
        with mock.patch('challenges.services.call_ai', return_value={'related': True, 'reason': '인증 글'}):
            res = self.client.post(url, {'title': '오늘 커피 참음', 'content': '텀블러 사용'})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['relevance'], 'related')

        with mock.patch('challenges.services.call_ai', side_effect=AIUnavailable('down')):
            res = self.client.post(url, {'title': '잡담', 'content': '날씨 좋다'})
        self.assertEqual(res.data['relevance'], 'unknown')

        # 댓글은 모임 멤버가 아니어도 작성 가능
        post_id = res.data['id']
        self.client.force_authenticate(self.guest)
        res = self.client.post(f'{url}{post_id}/comments/', {'content': '좋아요!'})
        self.assertEqual(res.status_code, 201, res.data)

    def test_block_unrelated_by_default(self):
        url = f'/api/v1/challenges/{self.cid}/posts/'
        with mock.patch('challenges.services.call_ai', return_value={'related': False, 'reason': '무관'}):
            res = self.client.post(url, {'title': '광고', 'content': '광고'})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.client.get(url).data['count'], 0)

    def test_block_unrelated_on_edit(self):
        url = f'/api/v1/challenges/{self.cid}/posts/'
        with mock.patch('challenges.services.call_ai', return_value={'related': True, 'reason': '인증'}):
            post_id = self.client.post(url, {'title': '인증', 'content': '커피 참음'}).data['id']
        with mock.patch('challenges.services.call_ai', return_value={'related': False, 'reason': '무관'}):
            res = self.client.patch(f'{url}{post_id}/', {'content': '광고'})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.client.get(f'{url}{post_id}/').data['content'], '커피 참음')

    def test_malformed_ai_response_is_held(self):
        """AI 응답이 JSON 객체가 아니거나 related 가 참/거짓이 아니면 500 없이 판단 보류"""
        url = f'/api/v1/challenges/{self.cid}/posts/'
        for bad in (['related'], {'related': 'yes', 'reason': '애매'}):
            with mock.patch('challenges.services.call_ai', return_value=bad):
                res = self.client.post(url, {'title': '인증', 'content': '커피 참음'})
            self.assertEqual(res.status_code, 201, res.data)
            self.assertEqual(res.data['relevance'], 'unknown')

    @override_settings(CHALLENGE_POST_BLOCK_UNRELATED=False)
    def test_mark_only_when_block_off(self):
        with mock.patch('challenges.services.call_ai', return_value={'related': False, 'reason': '무관'}):
            res = self.client.post(f'/api/v1/challenges/{self.cid}/posts/', {'title': '광고', 'content': '광고'})
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data['relevance'], 'unrelated')

    def test_only_creator_can_edit(self):
        self.client.force_authenticate(self.member)
        res = self.client.patch(f'/api/v1/challenges/{self.cid}/', {'title': '바꿈'})
        self.assertEqual(res.status_code, 403)

    def test_recommendations(self):
        self.client.force_authenticate(self.member)
        res = self.client.get('/api/v1/recommendations/challenges/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data[0]['id'], self.cid)


class CapacityTests(APITestCase):
    """정원이 찬 챌린지: 참여 가능 목록·추천에서 빠지고, 정원을 넘겨 들어갈 수 없음"""

    def setUp(self):
        self.owner = User.objects.create_user('owner', password='x', nickname='방장')
        self.member = User.objects.create_user('member', password='x', nickname='멤버')
        self.guest = User.objects.create_user('guest', password='x', nickname='손님')
        self.client.force_authenticate(self.owner)
        self.full = self.client.post('/api/v1/challenges/', {**CHALLENGE, 'title': '정원 2명'}, format='json').data['id']
        self.open = self.client.post('/api/v1/challenges/', {**CHALLENGE, 'title': '정원 없음', 'max_members': None},
                                     format='json').data['id']
        self.client.force_authenticate(self.member)
        self.client.post(f'/api/v1/challenges/{self.full}/members/')  # 방장 + 멤버 = 2명, 정원 참

    def ids(self, res):
        rows = res.data['results'] if isinstance(res.data, dict) else res.data
        return [row['id'] for row in rows]

    def test_full_challenge_hidden_from_joinable_list(self):
        self.client.force_authenticate(self.guest)
        joinable = self.ids(self.client.get('/api/v1/challenges/?recruiting=true'))
        self.assertNotIn(self.full, joinable)
        self.assertIn(self.open, joinable)
        self.assertIn(self.full, self.ids(self.client.get('/api/v1/challenges/')))  # 전체 목록에는 보임

    def test_full_challenge_not_recommended(self):
        self.client.force_authenticate(self.guest)
        self.assertEqual(self.ids(self.client.get('/api/v1/recommendations/challenges/')), [self.open])

    def test_join_rechecks_capacity_inside_lock(self):
        from challenges.models import Membership
        self.client.force_authenticate(self.guest)
        res = self.client.post(f'/api/v1/challenges/{self.full}/members/')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(Membership.objects.filter(challenge_id=self.full).count(), 2)
        # 정원을 늘리면 다시 참여 가능, 응답의 멤버 수도 맞음
        self.client.force_authenticate(self.owner)
        self.client.patch(f'/api/v1/challenges/{self.full}/', {'max_members': 3}, format='json')
        self.client.force_authenticate(self.guest)
        res = self.client.post(f'/api/v1/challenges/{self.full}/members/')
        self.assertEqual((res.status_code, res.data['member_count']), (201, 3))

    def test_change_capacity(self):
        self.client.force_authenticate(self.owner)
        url = f'/api/v1/challenges/{self.full}/'
        self.assertEqual(self.client.patch(url, {'max_members': 1}, format='json').status_code, 400)  # 멤버 2명보다 적게
        self.assertEqual(self.client.patch(url, {'max_members': None}, format='json').data['max_members'], None)
        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.patch(url, {'max_members': 10}, format='json').status_code, 403)  # 방장만


class AIWriteThrottleTests(APITestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.owner = User.objects.create_user('owner', password='x', nickname='방장')
        self.client.force_authenticate(self.owner)
        self.cid = self.client.post('/api/v1/challenges/', CHALLENGE, format='json').data['id']

    @mock.patch('challenges.services.call_ai', side_effect=AIUnavailable('down'))
    def test_post_writes_limited_but_reads_free(self, _ai):
        from common.throttles import AIWriteThrottle
        url = f'/api/v1/challenges/{self.cid}/posts/'
        with mock.patch.object(AIWriteThrottle, 'rate', '2/day', create=True):
            codes = [self.client.post(url, {'title': f'인증 {i}', 'content': '커피 안 마심'}).status_code for i in range(3)]
            self.assertEqual(codes, [201, 201, 429])
            self.assertEqual(self.client.get(url).status_code, 200)


class QueryCountTests(APITestCase):
    """목록 쿼리 수가 줄 수에 따라 늘지 않음"""

    def count_queries(self, url):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as ctx:
            self.assertEqual(self.client.get(url).status_code, 200)
        return len(ctx.captured_queries)

    def make(self, n):
        from challenges.models import Challenge, Membership
        from community.models import Post
        for i in range(n):
            ch = Challenge.objects.create(creator=self.user, title=f'c{i}', what='x', start_on='2026-12-01', end_on='2027-01-31')
            Membership.objects.create(challenge=ch, user=self.user)
            ch.like_users.add(self.user)
            Post.objects.create(author=self.user, title=f'p{i}', content='x').like_users.add(self.user)

    def test_list_queries_do_not_grow(self):
        self.user = User.objects.create_user('q', password='x', nickname='큐')
        self.client.force_authenticate(self.user)
        self.make(2)
        few = [self.count_queries(u) for u in ('/api/v1/challenges/', '/api/v1/posts/')]
        self.make(8)
        many = [self.count_queries(u) for u in ('/api/v1/challenges/', '/api/v1/posts/')]
        self.assertEqual(few, many)
        res = self.client.get('/api/v1/challenges/').data['results'][0]
        self.assertTrue(res['is_member'] and res['is_liked'])
        self.assertTrue(self.client.get('/api/v1/posts/').data['results'][0]['is_liked'])
