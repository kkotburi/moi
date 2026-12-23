from datetime import date, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from common.ai import AIUnavailable

from . import rules

User = get_user_model()

CHALLENGE = {
    'title': '커피 줄이기', 'what': '카페 음료',
    'start_on': str(timezone.localdate()), 'end_on': str(timezone.localdate() + timedelta(days=180)),
    'target_amount': 30000, 'target_text': '주 2회 이하', 'max_members': 2,
}


def challenge_body(**extra):
    """카테고리는 필수라 카페·간식 카테고리를 붙인 기본 챌린지 본문"""
    from ledger.models import Category
    cafe, _ = Category.objects.get_or_create(code='cafe', defaults={'name': '카페·간식'})
    return {**CHALLENGE, 'category': cafe.id, **extra}


def create_backdated(client, body):
    """이미 시작한 챌린지가 필요한 테스트용: 시작일은 만들 때 오늘부터라 오늘로 만든 뒤 DB에서 앞당김"""
    from challenges.models import Challenge
    start, end = date.fromisoformat(body['start_on']), date.fromisoformat(body['end_on'])
    today = timezone.localdate()
    res = client.post('/api/v1/challenges/', {**body, 'start_on': str(max(start, today)), 'end_on': str(max(end, today))},
                      format='json')
    if res.status_code == 201 and start < today:  # 이미 끝난 챌린지면 종료일도 되돌림
        Challenge.objects.filter(pk=res.data['id']).update(start_on=start, end_on=end)
    return res


class ChallengeTests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user('owner', password='x', nickname='방장')
        self.member = User.objects.create_user('member', password='x', nickname='멤버')
        self.guest = User.objects.create_user('guest', password='x', nickname='손님')
        self.client.force_authenticate(self.owner)
        res = self.client.post('/api/v1/challenges/', challenge_body(), format='json')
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

    @override_settings(CHALLENGE_POST_BLOCK_UNRELATED=True)
    def test_block_unrelated_when_on(self):
        url = f'/api/v1/challenges/{self.cid}/posts/'
        with mock.patch('challenges.services.call_ai', return_value={'related': False, 'reason': '무관'}):
            res = self.client.post(url, {'title': '광고', 'content': '광고'})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.client.get(url).data['count'], 0)

    @override_settings(CHALLENGE_POST_BLOCK_UNRELATED=True)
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

    def test_unrelated_saved_with_low_badge_by_default(self):
        """기본값: 관련도 낮은 글도 올라가고 '관련도 낮음'으로 표시, ?relevance=unrelated 로 거를 수 있음"""
        url = f'/api/v1/challenges/{self.cid}/posts/'
        with mock.patch('challenges.services.call_ai', return_value={'related': False, 'reason': '무관'}):
            res = self.client.post(url, {'title': '광고', 'content': '광고'})
        self.assertEqual(res.status_code, 201)
        self.assertEqual((res.data['relevance'], res.data['relevance_display']), ('unrelated', '관련도 낮음'))
        self.assertEqual([p['id'] for p in self.client.get(url, {'relevance': 'unrelated'}).data['results']], [res.data['id']])

    def test_only_creator_can_edit(self):
        self.client.force_authenticate(self.member)
        res = self.client.patch(f'/api/v1/challenges/{self.cid}/', {'title': '바꿈'})
        self.assertEqual(res.status_code, 403)

    def test_recommendations(self):
        self.client.force_authenticate(self.member)
        res = self.client.get('/api/v1/recommendations/challenges/')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data[0]['id'], self.cid)


class GoalTypeTests(APITestCase):
    """목표는 금액과 횟수 중 하나 (12/19 회의). 횟수는 하루·일주일·기간 전체 기준"""
    URL = '/api/v1/challenges/'

    def setUp(self):
        self.owner = User.objects.create_user('owner', password='x', nickname='방장')
        self.client.force_authenticate(self.owner)

    def post(self, **goal):
        body = challenge_body(**{'target_amount': None, 'target_text': '', **goal})
        return self.client.post(self.URL, body, format='json')

    def test_count_goal_fills_text(self):
        res = self.post(target_count=3, target_count_unit='week')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data['target_count'], res.data['target_count_unit']), (3, 'week'))
        self.assertIsNone(res.data['target_amount'])
        self.assertEqual(res.data['target_text'], '일주일에 3회 이하')
        self.assertEqual(self.post(target_count=0, target_count_unit='day').data['target_text'], '하루 0회 이하')
        self.assertEqual(self.post(target_count=5, target_count_unit='total').data['target_text'], '기간 동안 5회 이하')

    def test_only_one_goal_and_unit_required(self):
        res = self.post(target_amount=30000, target_count=3, target_count_unit='week')
        self.assertEqual(res.status_code, 400)
        self.assertIn('target_count', res.data)
        res = self.post(target_count=3)
        self.assertEqual(res.status_code, 400)
        self.assertIn('target_count_unit', res.data)
        self.assertEqual(self.post(target_count=101, target_count_unit='day').status_code, 400)
        # 금액만 고르면 횟수 기준은 비움
        res = self.post(target_amount=30000, target_count_unit='week')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual((res.data['target_count_unit'], res.data['target_text']), ('', ''))

    def test_switch_count_to_amount_on_edit(self):
        cid = self.post(target_count=2, target_count_unit='day').data['id']
        res = self.client.patch(f'{self.URL}{cid}/', {'target_count': None, 'target_amount': 50000}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data['target_amount'], res.data['target_count'], res.data['target_count_unit'],
                          res.data['target_text']), (50000, None, '', ''))
        # 금액이 있는데 횟수만 보내면 둘 다 있게 되므로 막음
        res = self.client.patch(f'{self.URL}{cid}/', {'target_count': 1, 'target_count_unit': 'week'}, format='json')
        self.assertEqual(res.status_code, 400)


class CapacityTests(APITestCase):
    """정원이 찬 챌린지: 참여 가능 목록·추천에서 빠지고, 정원을 넘겨 들어갈 수 없음"""

    def setUp(self):
        self.owner = User.objects.create_user('owner', password='x', nickname='방장')
        self.member = User.objects.create_user('member', password='x', nickname='멤버')
        self.guest = User.objects.create_user('guest', password='x', nickname='손님')
        self.client.force_authenticate(self.owner)
        self.full = self.client.post('/api/v1/challenges/', challenge_body(title='정원 2명'), format='json').data['id']
        self.open = self.client.post('/api/v1/challenges/', challenge_body(title='정원 없음', max_members=None),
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


class ProfileListTests(APITestCase):
    """프로필: 참여한 챌린지(?member=), 좋아요한 챌린지(?liked=true, 본인만), 작성한 글(challenge-posts/?author=)"""

    def setUp(self):
        from challenges.models import Challenge, ChallengePost, Membership
        self.me = User.objects.create_user('me', password='x', nickname='나')
        self.other = User.objects.create_user('other', password='x', nickname='남')
        today = timezone.localdate()
        def make(title, creator, **extra):
            ch = Challenge.objects.create(creator=creator, title=title, what='x', start_on=today,
                                          end_on=today + timedelta(days=6), **extra)
            Membership.objects.create(challenge=ch, user=creator)
            return ch
        self.group = make('함께', self.other)
        Membership.objects.create(challenge=self.group, user=self.me)
        self.solo = make('혼자', self.me, is_solo=True, max_members=1, is_recruiting=False)
        self.left = make('나간 모임', self.other)
        Membership.objects.create(challenge=self.left, user=self.me, left_at=timezone.now())
        self.group.like_users.add(self.me)
        self.left.like_users.add(self.other)
        ChallengePost.objects.create(challenge=self.group, author=self.me, title='공개 글', content='c')
        ChallengePost.objects.create(challenge=self.solo, author=self.me, title='메모', content='c', is_private=True)
        ChallengePost.objects.create(challenge=self.solo, author=self.me, title='혼자 글', content='c')

    def titles(self, url):
        return sorted(c['title'] for c in self.client.get(url).data['results'])

    def test_member_and_liked_lists(self):
        self.client.force_authenticate(self.me)
        self.assertEqual(self.titles('/api/v1/challenges/?member=me'), ['함께', '혼자'])  # 나간 모임 제외
        self.assertEqual(self.titles('/api/v1/challenges/?liked=true'), ['함께'])
        self.assertEqual(self.client.get('/api/v1/profiles/me/').data['challenge_count'], 2)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.titles('/api/v1/challenges/?member=me'), ['함께'])  # 남의 혼자 하기는 안 보임
        self.assertEqual(self.client.get('/api/v1/profiles/me/').data['challenge_count'], 1)
        self.assertEqual(self.titles('/api/v1/challenges/?liked=true'), ['나간 모임'])  # 내 좋아요만
        self.client.force_authenticate(None)
        self.assertEqual(self.titles('/api/v1/challenges/?liked=true'), [])
        self.assertEqual(self.titles('/api/v1/challenges/?member=nobody'), [])

    def test_authored_posts(self):
        url = '/api/v1/challenge-posts/?author=me'
        self.client.force_authenticate(self.other)
        rows = self.client.get(url).data['results']
        self.assertEqual([(r['title'], r['challenge_title']) for r in rows], [('공개 글', '함께')])
        self.client.force_authenticate(self.me)
        self.assertEqual(sorted(r['title'] for r in self.client.get(url).data['results']), ['공개 글', '메모', '혼자 글'])
        self.assertEqual(self.client.get('/api/v1/challenge-posts/').status_code, 400)


class AIWriteThrottleTests(APITestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.owner = User.objects.create_user('owner', password='x', nickname='방장')
        self.client.force_authenticate(self.owner)
        self.cid = self.client.post('/api/v1/challenges/', challenge_body(), format='json').data['id']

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
        for i in range(n):
            ch = Challenge.objects.create(creator=self.user, title=f'c{i}', what='x', start_on='2026-12-01', end_on='2027-01-31')
            Membership.objects.create(challenge=ch, user=self.user)
            ch.like_users.add(self.user)

    def test_list_queries_do_not_grow(self):
        self.user = User.objects.create_user('q', password='x', nickname='큐')
        self.client.force_authenticate(self.user)
        self.make(2)
        few = self.count_queries('/api/v1/challenges/')
        self.make(8)
        many = self.count_queries('/api/v1/challenges/')
        self.assertEqual(few, many)
        res = self.client.get('/api/v1/challenges/').data['results'][0]
        self.assertTrue(res['is_member'] and res['is_liked'])


class RulePreviewTests(APITestCase):
    """챌린지 규칙 시뮬레이션: 내역 기반·간편 입력이 같은 계산 함수를 쓰는지, 범위·예외 처리"""
    URL = '/api/v1/challenges/rule-preview/'
    START, END = '2026-12-01', '2026-12-17'  # 17일

    def setUp(self):
        from datetime import date, timedelta

        from ledger.models import Category, Expense
        self.date, self.timedelta, self.Expense = date, timedelta, Expense
        self.user = User.objects.create_user('saver', password='x', nickname='절약')
        self.cafe = Category.objects.create(code='cafe', name='카페·간식')
        self.bus = Category.objects.create(code='transport', name='교통')
        self.client.force_authenticate(self.user)

    def spend(self, day, amount, category=None):
        self.Expense.objects.create(user=self.user, category=category or self.cafe, title='x', amount=amount,
                                    spent_on=self.date(2026, 12, day))

    def every_day_two_coffees(self):
        for day in range(1, 18):
            self.spend(day, 5000)
            self.spend(day, 5000)

    def preview(self, **body):
        body = {'category': self.cafe.id, 'start': self.START, 'end': self.END, **body}
        return self.client.post(self.URL, body, format='json')

    def saving(self, rule_type, value, **extra):
        res = self.preview(rule_type=rule_type, rule_value=value, **extra)
        self.assertEqual(res.status_code, 200, res.data)
        return res.data['result']

    def test_spec_example_numbers(self):
        self.every_day_two_coffees()
        res = self.preview()
        self.assertEqual(res.data['baseline']['base_cost'], 170000)
        self.assertEqual(res.data['baseline']['count'], 34)
        self.assertEqual(res.data['baseline']['unit_price'], 5000)
        self.assertIsNone(res.data['result'])
        # 횟수·하루 상한은 줄인 결제를 집 커피(1회 500원)로 대신한 비용을 더함
        # 하루 1회: 85,000 + 17건 × 500 / 하루 6,000원: 102,000 + (68,000 ÷ 5,000)건 × 500
        cases = {('max_unit_price', 3000): (102000, 68000), ('max_count', 1): (93500, 76500),
                 ('max_daily_amount', 6000): (108800, 61200)}
        for (rule_type, value), (expected, saving) in cases.items():
            result = self.saving(rule_type, value)
            self.assertEqual((result['base_cost'], result['expected_cost'], result['saving']), (170000, expected, saving))

    def test_quick_input_matches_ledger_for_same_pattern(self):
        quick = {'daily_count': '2.0', 'unit_price': 5000}
        self.every_day_two_coffees()
        for rule_type, value in (('max_unit_price', 3000), ('max_count', 1), ('max_count', 0),
                                 ('max_daily_amount', 6000)):
            ledger = self.saving(rule_type, value)
            by_input = self.saving(rule_type, value, quick=quick)
            for key in ('base_cost', 'expected_cost', 'saving', 'monthly_saving', 'yearly_saving'):
                self.assertEqual(ledger[key], by_input[key], (rule_type, key))

    def test_uneven_payments_are_counted_per_payment_and_per_day(self):
        self.spend(1, 2000)
        self.spend(1, 6000)
        self.spend(2, 4000)
        self.spend(2, 4000)
        self.spend(2, 4000)
        # 결제별 min(금액, 3000): 2000 + 3000 + 3000×3
        self.assertEqual(self.saving('max_unit_price', 3000)['expected_cost'], 14000)
        # 날짜별 min(건수, 1) × 그날 평균 4,000 → 2일 × 4,000, 줄인 3건 × 집 커피 500원
        self.assertEqual(self.saving('max_count', 1)['expected_cost'], 8000 + 1500)
        # 날짜별 min(합계, 9000): 8000 + 9000, 줄인 3,000원 ÷ 4,000원 = 0.75건 × 500원
        self.assertEqual(self.saving('max_daily_amount', 9000)['expected_cost'], 17000 + 375)

    def test_ranges_only_allow_lower_targets(self):
        self.spend(1, 5050)
        self.spend(1, 1000)
        ranges = self.preview().data['ranges']
        self.assertEqual(ranges['max_unit_price'], {'available': True, 'min': 100, 'max': 5000, 'step': 100})
        self.assertEqual(ranges['max_count'], {'available': True, 'min': 0, 'max': 1, 'step': 1})
        self.assertEqual(ranges['max_daily_amount'], {'available': True, 'min': 0, 'max': 6000, 'step': 100})
        for rule_type, value in (('max_unit_price', 5100), ('max_unit_price', 3050), ('max_count', 2),
                                 ('max_daily_amount', 6500), ('max_unit_price', 0)):
            self.assertEqual(self.preview(rule_type=rule_type, rule_value=value).status_code, 400, (rule_type, value))

    def test_cheap_payments_disable_price_rule(self):
        self.spend(1, 100)  # 100원보다 낮은 상한은 고를 수 없음
        ranges = self.preview().data['ranges']
        self.assertFalse(ranges['max_unit_price']['available'])
        self.assertEqual(self.preview(rule_type='max_unit_price', rule_value=100).status_code, 400)

    def test_no_records_asks_for_quick_input(self):
        res = self.preview()
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['baseline']['count'], 0)
        self.assertIsNone(res.data['baseline']['unit_price'])
        self.assertFalse(any(r['available'] for r in res.data['ranges'].values()))
        self.assertEqual(self.preview(rule_type='max_count', rule_value=0).status_code, 400)

    def test_no_substitute_for_price_rule_or_other_categories(self):
        # 결제 1건 상한은 '더 싼 것으로 바꾸기'라 대체 비용이 없고, 표에 없는 카테고리(교통)도 대체 비용 0
        self.every_day_two_coffees()
        self.assertIsNone(self.saving('max_unit_price', 3000)['substitute'])
        self.spend(1, 5000, self.bus)
        self.spend(1, 5000, self.bus)
        result = self.saving('max_count', 1, category=self.bus.id)
        self.assertIsNone(result['substitute'])
        self.assertEqual(result['saving'], 5000)

    def several(self, *categories, **body):
        body = {'categories': [c.id for c in categories], 'start': self.START, 'end': self.END, **body}
        return self.client.post(self.URL, body, format='json')

    def test_several_categories_share_one_goal(self):
        """여러 카테고리: 지출을 합쳐 규칙 하나로 계산하고, 대체 비용은 결제 수 비율로 평균"""
        self.spend(1, 5000)
        self.spend(1, 3000, self.bus)
        self.spend(2, 4000)
        self.spend(2, 8000, self.bus)
        res = self.several(self.cafe, self.bus)
        self.assertEqual(res.status_code, 200, res.data)
        self.assertIsNone(res.data['category'])
        self.assertEqual(res.data['category_label'], '카페·간식, 교통')
        self.assertEqual((res.data['baseline']['base_cost'], res.data['baseline']['count']), (20000, 4))
        self.assertFalse(res.data['ranges']['max_unit_price']['available'])  # 가격대가 달라 막음
        self.assertEqual(res.data['ranges']['max_daily_amount']['max'], 11900)  # 합친 하루 최대 12,000원

        # 하루 1회: 2건 × 평균 5,000 + 줄인 2건 × 평균 대체 비용 (카페 2건 × 500 ÷ 전체 4건 = 250)
        result = self.several(self.cafe, self.bus, rule_type='max_count', rule_value=1).data['result']
        self.assertEqual((result['expected_cost'], result['saving']), (10500, 9500))
        self.assertEqual(result['substitute'],
                         {'mode': 'default', 'label': '집에서 타 먹는 커피·간식', 'unit_cost': 250, 'count': 2.0,
                          'count_basis': 'reduced_transactions', 'cost': 500, 'capped': False})
        self.assertIn('1회 평균 250원', result['assumption'])
        self.assertEqual(result['rule_text'], '카페·간식, 교통 하루 1회 이하')
        # 하루 6,000원: 합계 8,000·12,000 → 12,000 + 줄인 8,000 ÷ 5,000 = 1.6건 × 250
        result = self.several(self.cafe, self.bus, rule_type='max_daily_amount', rule_value=6000).data['result']
        self.assertEqual(result['expected_cost'], 12400)
        self.assertEqual(self.several(self.cafe, self.bus, rule_type='max_unit_price', rule_value=3000).status_code, 400)

    def test_several_with_one_or_repeated_category_is_same_as_single(self):
        self.every_day_two_coffees()
        single = self.preview(rule_type='max_count', rule_value=1).data
        self.assertEqual(self.several(self.cafe, self.cafe, rule_type='max_count', rule_value=1).data, single)

    def test_several_categories_input_validation(self):
        from ledger.models import Category
        self.spend(1, 5000)
        self.assertEqual(self.several().status_code, 400)  # 빈 목록
        self.assertEqual(self.several(self.cafe, category=self.cafe.id).status_code, 400)  # 둘 다 보냄
        self.assertEqual(self.client.post(self.URL, {'start': self.START, 'end': self.END}, format='json').status_code, 400)
        quick = {'daily_count': '1.0', 'unit_price': 5000}
        self.assertEqual(self.several(self.cafe, self.bus, quick=quick).status_code, 400)
        # 고정비가 하나라도 섞이면 막음
        telecom = Category.objects.create(code='telecom', name='통신')
        ranges = self.several(self.cafe, telecom).data['ranges']
        self.assertTrue(all(not r['available'] and '고정비' in r['reason'] for r in ranges.values()))

    def test_several_categories_compare_with_matching_group(self):
        """가계동향 묶음(외식·배달·카페)을 모두 고르면 비교하고, 일부만 고르면 비교하지 않음"""
        from ledger.models import Category
        from stats.models import HouseholdSpending
        food = [Category.objects.create(code='eating_out', name='외식'), Category.objects.create(code='delivery', name='배달')]
        HouseholdSpending.objects.create(year=2025, household_size=self.user.household_size or 1,
                                         item_code='food_out', item_name='음식·숙박', monthly_amount=300000)
        self.spend(1, 17000)
        data = self.several(self.cafe, *food).data
        self.assertEqual(data['category_label'], '카페·간식 외 2개')
        self.assertTrue(data['comparison']['available'], data['comparison'])
        self.assertEqual((data['comparison']['my_monthly'], data['comparison']['average']), (30000, 300000))
        self.assertFalse(self.several(self.cafe, food[0]).data['comparison']['available'])

    def test_monthly_and_yearly_savings_are_rounded(self):
        from challenges.rules import rough
        self.assertEqual([rough(v) for v in (0, 1249, 1250, 67036, 1237350, -1250)],
                         [0, 1200, 1300, 67000, 1240000, -1300])
        self.every_day_two_coffees()
        result = self.saving('max_count', 1)   # 17일에 76,500원 → 30일 135,000원, 365일 1,642,500원
        self.assertEqual((result['monthly_saving'], result['yearly_saving']), (135000, 1640000))

    def test_quick_fractional_count_and_rounding(self):
        quick = {'daily_count': '0.3', 'unit_price': 15000}  # 17일 × 0.3 = 5.1건
        res = self.preview(quick=quick)
        self.assertEqual(res.data['baseline']['base_cost'], 76500)
        self.assertEqual(res.data['ranges']['max_count']['max'], 0)
        result = self.saving('max_count', 0, quick=quick)
        # 5.1건을 모두 집 커피(500원)로 대신: 2,550원
        self.assertEqual((result['expected_cost'], result['saving']), (2550, 73950))
        self.assertEqual(result['substitute'], {
            'mode': 'default', 'label': '집에서 타 먹는 커피·간식', 'unit_cost': 500, 'count': 5.1,
            'count_basis': 'estimated', 'cost': 2550, 'capped': False})

    # ---- 개선 지침 30장의 계산 예시 (A~F)
    AMOUNTS = ('base_cost', 'spent_cost', 'expected_cost', 'saving')

    def amounts(self, result):
        """금액 4개. 화면의 식이 1원도 어긋나지 않는지도 같이 확인"""
        cost = result['substitute']['cost'] if result['substitute'] else 0
        self.assertEqual(result['spent_cost'] + cost, result['expected_cost'])
        self.assertEqual(result['base_cost'] - result['spent_cost'], result['gross_saving'])
        self.assertEqual(result['gross_saving'] - cost, result['saving'])
        return tuple(result[key] for key in self.AMOUNTS)

    def test_scenario_a_and_f_price_and_daily_limit(self):
        self.spend(1, 3000)
        self.spend(1, 5000)
        self.assertEqual(self.amounts(self.saving('max_unit_price', 4000)), (8000, 7000, 7000, 1000))
        result = self.saving('max_daily_amount', 6000)
        self.assertEqual(self.amounts(result), (8000, 6000, 6250, 1750))
        self.assertEqual((result['substitute']['count'], result['substitute']['count_basis']), (0.5, 'estimated'))

    def test_scenario_b_c_d_substitute_modes(self):
        """5,000원씩 하루 2회 30일 → 하루 1회. 대체 비용: 기본 500원 / 직접 1,000원 / 없음"""
        for offset in range(30):
            for _ in range(2):
                self.Expense.objects.create(user=self.user, category=self.cafe, title='x', amount=5000,
                                            spent_on=self.date(2026, 11, 1) + self.timedelta(offset))
        # 7일 금액은 하루 평균 절약액 × 7 (135,000원이면 31,500원 → 32,000원)
        cases = [(None, (300000, 150000, 165000, 135000), 0.45),
                 ({'mode': 'default'}, (300000, 150000, 165000, 135000), 0.45),
                 ({'mode': 'custom', 'unit_cost': 1000}, (300000, 150000, 180000, 120000), 0.4),
                 ({'mode': 'custom', 'unit_cost': 0}, (300000, 150000, 150000, 150000), 0.5),
                 ({'mode': 'none'}, (300000, 150000, 150000, 150000), 0.5)]
        weeks = {135000: 32000, 120000: 28000, 150000: 35000}
        for options, amounts, rate in cases:
            extra = {'substitute_options': options} if options else {}
            result = self.saving('max_count', 1, start='2026-11-01', end='2026-11-30', challenge_days=7, **extra)
            self.assertEqual(self.amounts(result), amounts, options)
            self.assertEqual(result['saving_rate'], rate)
            self.assertEqual(result['challenge_saving'], weeks[amounts[3]])
        self.assertIsNone(result['substitute'])

    def test_scenario_e_count_uses_average_of_each_day(self):
        self.spend(1, 3000)
        self.spend(1, 3000)
        self.spend(2, 10000)  # 이미 하루 1회라 그대로
        result = self.saving('max_count', 1)
        self.assertEqual(self.amounts(result), (16000, 13000, 13500, 2500))
        self.assertEqual((result['substitute']['count'], result['substitute']['count_basis']),
                         (1.0, 'reduced_transactions'))

    def test_default_substitute_never_exceeds_that_day_average(self):
        self.spend(1, 300)
        self.spend(1, 300)
        self.spend(2, 10000)
        result = self.saving('max_count', 1)
        # 줄인 결제가 300원이라 집 커피도 500원이 아니라 300원까지만
        self.assertEqual(self.amounts(result), (10600, 10300, 10600, 0))
        self.assertTrue(result['substitute']['capped'])

    def test_several_categories_substitute_follows_reduced_day(self):
        """줄어든 날에 쓴 카테고리만 대체 비용에 들어감"""
        self.spend(1, 3000)
        self.spend(2, 2000, self.bus)
        self.spend(2, 4000, self.bus)
        result = self.several(self.cafe, self.bus, rule_type='max_count', rule_value=1).data['result']
        self.assertIsNone(result['substitute'])  # 교통만 줄어듦
        self.assertEqual(self.amounts(result), (9000, 6000, 6000, 3000))
        result = self.several(self.cafe, self.bus, rule_type='max_count', rule_value=0,
                              substitute_options={'mode': 'none'}).data['result']
        self.assertEqual(self.amounts(result), (9000, 0, 0, 9000))

    def test_custom_substitute_can_increase_spending(self):
        """직접 입력한 값은 낮추지 않고, 줄인 지출보다 비싸면 절약액이 음수"""
        self.spend(1, 3000)
        self.spend(1, 3000)
        options = {'mode': 'custom', 'unit_cost': 5000}
        result = self.saving('max_count', 1, substitute_options=options)
        self.assertEqual(self.amounts(result), (6000, 3000, 8000, -2000))
        self.assertEqual((result['substitute']['unit_cost'], result['substitute']['capped']), (5000, False))
        self.assertLess(result['monthly_saving'], 0)
        # 기본 대체 비용이 없는 카테고리와 간편 입력에도 쓸 수 있고, 결제 1건 상한에는 더하지 않음
        self.spend(1, 4000, self.bus)
        result = self.saving('max_count', 0, category=self.bus.id, substitute_options={'mode': 'custom', 'unit_cost': 1000})
        self.assertEqual(result['saving'], 3000)
        quick = {'daily_count': '2.0', 'unit_price': 5000}
        result = self.saving('max_count', 1, quick=quick, substitute_options={'mode': 'custom', 'unit_cost': 1000})
        self.assertEqual(self.amounts(result), (170000, 85000, 102000, 68000))
        self.assertIsNone(self.saving('max_unit_price', 2000, substitute_options=options)['substitute'])

    def test_substitute_options_validation(self):
        self.spend(1, 5000)
        for options in ({'mode': 'custom'}, {'mode': 'custom', 'unit_cost': -1}, {'mode': 'custom', 'unit_cost': 'abc'},
                        {'mode': 'custom', 'unit_cost': 1_000_001}, {'mode': 'none', 'unit_cost': 500},
                        {'mode': 'free'}, {'unit_cost': 500}):
            res = self.preview(rule_type='max_count', rule_value=0, substitute_options=options)
            self.assertEqual(res.status_code, 400, options)
        res = self.several(self.cafe, self.bus, substitute_options={'mode': 'custom', 'unit_cost': 500})
        self.assertEqual(res.status_code, 400)
        self.assertIn('substitute_options', res.data)

    def test_expected_and_parts_always_add_up(self):
        """나누어떨어지지 않는 금액에서도 유지 지출 + 대체 비용 = 예상 지출"""
        for amount in (3333, 1001, 2502):
            self.spend(1, amount)
        for rule_type, value in (('max_count', 1), ('max_count', 2), ('max_daily_amount', 4100), ('max_unit_price', 2000)):
            self.amounts(self.saving(rule_type, value))

    def test_data_quality_levels(self):
        def quality():
            return self.preview().data['data_quality']
        self.assertEqual((quality()['level'], len(quality()['warnings'])), ('none', 1))
        levels = {}
        for count in range(1, 16):
            self.spend(count, 5000)
            levels[count] = quality()['level']
        self.assertEqual([levels[n] for n in (1, 4, 5, 14, 15)], ['low', 'low', 'fair', 'fair', 'good'])
        self.assertEqual((quality()['transaction_count'], quality()['active_days'], quality()['warnings']), (15, 15, []))
        self.assertEqual(self.preview().data['baseline']['active_day_average'], 5000)
        self.assertIsNone(self.preview(quick={'daily_count': '1.0', 'unit_price': 5000}).data['data_quality'])

    def test_period_counts_only_until_today(self):
        today = timezone.localdate()
        day = lambda offset: (today + self.timedelta(offset)).isoformat()
        for offset in (0, 3):  # 3일 뒤는 예정 지출
            self.Expense.objects.create(user=self.user, category=self.cafe, title='x', amount=5000,
                                        spent_on=today + self.timedelta(offset))
        data = self.preview(start=day(-9), end=day(10)).data
        self.assertEqual((data['requested_days'], data['effective_days'], data['effective_end'], data['days']),
                         (20, 10, day(0), 10))
        self.assertEqual(data['baseline']['base_cost'], 5000)
        # 전부 미래: 기록 없음과 다른 이유
        data = self.preview(start=day(1), end=day(10)).data
        self.assertEqual((data['effective_days'], data['effective_end']), (0, None))
        self.assertIn('아직 오지 않은 기간', data['ranges']['max_count']['reason'])
        self.assertIn('아직 오지 않은 기간', data['data_quality']['warnings'][0])
        # 간편 입력은 고른 기간 전체를 가정
        data = self.preview(start=day(1), end=day(10), quick={'daily_count': '1.0', 'unit_price': 5000}).data
        self.assertEqual((data['effective_days'], data['effective_end']), (10, day(10)))

    # ---- 절약 방법 비교 (rule-compare)
    def compare(self, **body):
        body = {'category': self.cafe.id, 'start': self.START, 'end': self.END, **body}
        res = self.client.post('/api/v1/challenges/rule-compare/', body, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        return res.data['candidates']

    def test_compare_matches_preview(self):
        """후보의 값은 같은 목표로 rule-preview 를 부른 결과와 똑같음"""
        for day in range(1, 5):
            for amount in (5000, 5000, 4000):
                self.spend(day, amount)
        none = {'substitute_options': {'mode': 'none'}}
        for extra in ({}, none, {'quick': {'daily_count': '3.0', 'unit_price': 5000}}):
            candidates = self.compare(**extra)
            self.assertEqual([c['rule_type'] for c in candidates],
                             ['max_unit_price', 'max_count', 'max_count', 'max_daily_amount'])
            self.assertEqual([c['rule_value'] for c in candidates][:3], [3500, 2, 1])
            for c in candidates:
                self.assertEqual(c, self.saving(c['rule_type'], c['rule_value'], **extra))

    def test_compare_drops_unavailable_and_useless_ways(self):
        self.assertEqual(self.compare(), [])  # 기록 없음
        self.spend(1, 5000)  # 하루 1회뿐이라 횟수로는 0회밖에 없음 → 제안하지 않음
        self.assertEqual([c['rule_type'] for c in self.compare()], ['max_unit_price', 'max_daily_amount'])
        self.spend(1, 5000)
        # 대체 비용이 결제 금액보다 비싸면 절약되지 않아 빠짐
        costly = self.compare(substitute_options={'mode': 'custom', 'unit_cost': 9000})
        self.assertEqual([c['rule_type'] for c in costly], ['max_unit_price'])
        # 여러 카테고리는 결제 1건 상한을 뺌
        self.spend(1, 3000, self.bus)
        body = {'categories': [self.cafe.id, self.bus.id], 'start': self.START, 'end': self.END}
        res = self.client.post('/api/v1/challenges/rule-compare/', body, format='json')
        self.assertNotIn('max_unit_price', [c['rule_type'] for c in res.data['candidates']])

    def test_compare_blocks_essential_and_needs_login(self):
        from ledger.models import Category
        medical = Category.objects.create(code='medical', name='의료·병원')
        self.spend(1, 5000, medical)
        self.assertEqual(self.compare(category=medical.id), [])
        url = '/api/v1/challenges/rule-compare/'
        self.assertEqual(self.client.post(url, {'category': self.cafe.id}, format='json').status_code, 400)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(url, {}, format='json').status_code, 401)

    def test_compare_reads_ledger_once(self):
        self.every_day_two_coffees()
        with mock.patch('challenges.rules.ledger_baseline', wraps=rules.ledger_baseline) as baseline:
            self.compare()
        self.assertEqual(baseline.call_count, 1)

    def test_chart_fills_empty_days_and_groups_long_periods(self):
        self.spend(1, 3000)
        self.spend(1, 2000)
        self.spend(3, 4000)
        data = self.preview().data
        self.assertEqual((data['chart']['unit'], len(data['chart']['points'])), ('day', 17))
        self.assertEqual([(p['amount'], p['count']) for p in data['chart']['points'][:3]], [(5000, 2), (0, 0), (4000, 1)])
        self.assertEqual(data['baseline']['weekly_count'], 1.2)  # 3건 ÷ 17일 × 7
        chart = self.preview(start='2026-10-01').data['chart']  # 78일 → 일주일씩 12개, 마지막은 하루
        self.assertEqual((chart['unit'], len(chart['points'])), ('week', 12))
        self.assertEqual((chart['points'][-1]['start'], chart['points'][-1]['end']), ('2026-12-17', '2026-12-17'))
        self.assertEqual(sum(p['amount'] for p in chart['points']), 9000)
        self.assertIsNone(self.preview(rule_type='max_count', rule_value=1).data['chart'])
        self.assertIsNone(self.preview(quick={'daily_count': '1.0', 'unit_price': 5000}).data['chart'])

    def test_substitute_defaults_for_screen(self):
        self.assertEqual(self.several(self.cafe, self.bus).data['substitute_defaults'],
                         [{'category': '카페·간식', 'label': '집에서 타 먹는 커피·간식', 'unit_cost': 500}])
        self.assertEqual(self.preview(category=self.bus.id).data['substitute_defaults'], [])

    def test_rough_boundaries(self):
        from challenges.rules import rough
        cases = {49: 0, 50: 100, 9949: 9900, 9950: 10000, 10000: 10000, 10499: 10000, 10500: 11000,
                 999499: 999000, 999500: 1000000, 1000000: 1000000, 1004999: 1000000, 1005000: 1010000}
        self.assertEqual({value: rough(value) for value in cases}, cases)

    def test_input_validation(self):
        self.assertEqual(self.preview(rule_type='max_count').status_code, 400)
        self.assertEqual(self.preview(rule_type='weekly', rule_value=1).status_code, 400)
        self.assertEqual(self.preview(category=999).status_code, 400)
        self.assertEqual(self.preview(start='2026-12-10', end='2026-12-01').status_code, 400)
        self.assertEqual(self.preview(quick={'daily_count': '0', 'unit_price': 5000}).status_code, 400)
        self.assertEqual(self.preview(quick={'daily_count': '1.0', 'unit_price': 50}).status_code, 400)

    def test_only_own_ledger_and_login_required(self):
        other = User.objects.create_user('other', password='x', nickname='남')
        self.Expense.objects.create(user=other, category=self.cafe, title='x', amount=9000,
                                    spent_on=self.date(2026, 12, 1))
        self.assertEqual(self.preview().data['baseline']['count'], 0)
        self.client.force_authenticate(None)
        self.assertEqual(self.preview().status_code, 401)

    def test_comparison_only_for_single_category_group(self):
        from stats.models import HouseholdSpending
        HouseholdSpending.objects.create(year=2025, household_size=1, item_code='T', item_name='교통',
                                         monthly_amount=300000, source='가계동향조사')
        self.spend(1, 17000, self.bus)
        cafe = self.preview().data['comparison']
        self.assertFalse(cafe['available'])
        bus = self.preview(category=self.bus.id).data['comparison']
        self.assertTrue(bus['available'])
        self.assertEqual((bus['my_monthly'], bus['average']), (30000, 300000))
        self.assertEqual(bus['diff_rate'], -0.9)


class RuleChallengeTests(APITestCase):
    """규칙이 있는 챌린지 만들기와 일일 기록 (성공 캘린더)"""

    def setUp(self):
        from datetime import timedelta

        from django.utils import timezone

        from ledger.models import Category
        self.td = timedelta
        self.today = timezone.localdate()
        self.cafe = Category.objects.create(code='cafe', name='카페·간식')
        self.owner = User.objects.create_user('rule-owner', password='x', nickname='방장')
        self.friend = User.objects.create_user('rule-friend', password='x', nickname='친구')
        self.stranger = User.objects.create_user('rule-stranger', password='x', nickname='남')
        self.client.force_authenticate(self.owner)

    def make(self, start_offset=-5, days=14, **extra):
        body = {
            'title': '3천 원 커피', 'category': self.cafe.id, 'rule_type': 'max_unit_price', 'rule_value': 3000,
            'start_on': str(self.today + self.td(days=start_offset)),
            'end_on': str(self.today + self.td(days=start_offset + days - 1)), **extra,
        }
        return create_backdated(self.client, body)

    def started(self, **extra):
        """5일 전에 시작했고 방장도 5일 전에 들어온 챌린지"""
        from datetime import datetime, time

        from django.utils import timezone

        from challenges.models import Membership
        res = self.make(**extra)
        self.assertEqual(res.status_code, 201, res.data)
        joined = timezone.make_aware(datetime.combine(self.today - self.td(days=5), time(9)))
        Membership.objects.filter(challenge_id=res.data['id']).update(joined_at=joined)
        return res.data['id']

    def day(self, offset):
        return str(self.today + self.td(days=offset))

    def put(self, cid, offset, value):
        return self.client.put(f'/api/v1/challenges/{cid}/logs/{self.day(offset)}/', {'value': value}, format='json')

    # ---------------------------------------------------------------- 가계부에서 불러오기
    def test_ledger_suggestion_per_rule(self):
        from ledger.models import Category, Expense

        from .models import ChallengeLog
        other = Category.objects.create(code='delivery', name='배달')
        day = self.today - self.td(days=1)
        for user, cat, amount in [(self.owner, self.cafe, 4500), (self.owner, self.cafe, 2000),
                                  (self.owner, other, 20000), (self.friend, self.cafe, 9000)]:
            Expense.objects.create(user=user, category=cat, title='x', amount=amount, spent_on=day)
        expected = {'max_unit_price': (3000, 4500, False), 'max_count': (2, 2, True),
                    'max_daily_amount': (7000, 6500, True)}
        for rule_type, (rule_value, value, success) in expected.items():
            cid = self.started(rule_type=rule_type, rule_value=rule_value)
            res = self.client.get(f'/api/v1/challenges/{cid}/logs/{self.day(-1)}/ledger/')
            self.assertEqual(res.status_code, 200, res.data)
            # 본인·같은 카테고리만 (친구 9,000원, 배달 20,000원 제외), 저장하지 않음
            self.assertEqual((res.data['value'], res.data['count'], res.data['success']), (value, 2, success))
        self.assertFalse(ChallengeLog.objects.exists())
        empty = self.client.get(f'/api/v1/challenges/{cid}/logs/{self.day(-2)}/ledger/').data
        self.assertEqual((empty['value'], empty['count']), (0, 0))
        self.assertEqual(self.client.get(f'/api/v1/challenges/{cid}/logs/{self.day(1)}/ledger/').status_code, 400)
        self.client.force_authenticate(self.stranger)
        self.assertEqual(self.client.get(f'/api/v1/challenges/{cid}/logs/{self.day(-1)}/ledger/').status_code, 403)

    # ---------------------------------------------------------------- 만들기
    def test_create_fills_rule_text_and_keeps_rule(self):
        res = self.make()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['rule_text'], '카페·간식 결제 1건 3,000원 이하')
        self.assertEqual(res.data['what'], '카페·간식 결제 1건 3,000원 이하')
        self.assertEqual(res.data['target_text'], '카페·간식 결제 1건 3,000원 이하')
        detail = self.client.get(f"/api/v1/challenges/{res.data['id']}/").data
        self.assertEqual((detail['rule_type'], detail['rule_value'], detail['duration_days']), ('max_unit_price', 3000, 14))

    def test_create_rule_validation(self):
        self.assertEqual(self.make(category=None).status_code, 400)
        self.assertEqual(self.make(rule_value=3050).status_code, 400)  # 100원 단위
        self.assertEqual(self.make(rule_type='max_count', rule_value=101).status_code, 400)
        self.assertEqual(self.make(rule_type='max_daily_amount', rule_value=1550).status_code, 400)  # 100원 단위
        self.assertEqual(self.make(rule_value=None).status_code, 400)
        self.assertEqual(self.make(rule_type='weekly').status_code, 400)
        self.assertEqual(self.make(rule_type='max_count', rule_value=0).status_code, 201)
        plain = {'title': '규칙 없음', 'category': self.cafe.id, 'start_on': self.day(0), 'end_on': self.day(6)}
        self.assertEqual(self.client.post('/api/v1/challenges/', plain, format='json').status_code, 400)  # what 필요
        plain['what'] = '배달 줄이기'
        res = self.client.post('/api/v1/challenges/', plain, format='json')
        self.assertEqual((res.status_code, list(res.data)), (400, ['target_amount']))  # 규칙이 없으면 목표가 필요
        plain['target_amount'] = 30000
        self.assertEqual(self.client.post('/api/v1/challenges/', plain, format='json').status_code, 201)
        # 규칙 챌린지에는 다른 목표를 함께 둘 수 없음
        self.assertEqual(self.make(target_amount=30000).status_code, 400)
        self.assertEqual(self.make(target_count=3, target_count_unit='week').status_code, 400)

    def test_fixed_cost_category_blocked(self):
        """고정비(통신·구독)는 규칙 범위를 막고, 규칙 챌린지로 만들 수 없음 (규칙 없는 챌린지는 가능)"""
        from ledger.models import Category
        telecom = Category.objects.create(code='telecom', name='통신')
        res = self.client.post('/api/v1/challenges/rule-preview/', {
            'category': telecom.id, 'start': self.day(-6), 'end': self.day(0),
            'quick': {'daily_count': '1.0', 'unit_price': 50000}}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertTrue(all(not r['available'] and '고정비' in r['reason'] for r in res.data['ranges'].values()))
        res = self.make(category=telecom.id)
        self.assertEqual(res.status_code, 400)
        self.assertIn('고정비', str(res.data['category']))
        plain = {'title': '요금제 바꾸기', 'what': '알뜰폰으로', 'category': telecom.id, 'target_amount': 30000,
                 'start_on': self.day(0), 'end_on': self.day(6)}
        self.assertEqual(self.client.post('/api/v1/challenges/', plain, format='json').status_code, 201)

    def test_fixed_cost_follows_my_setting(self):
        """고정비는 사용자가 고른 카테고리 기준 (12/20 결정): 카페를 고정비로 고르면 막히고, 통신을 빼면 계산됨"""
        from ledger.models import Category
        telecom = Category.objects.create(code='telecom', name='통신')
        self.owner.fixed_cost_codes = ['cafe']
        self.owner.save(update_fields=['fixed_cost_codes'])
        preview = {'start': self.day(-6), 'end': self.day(0), 'quick': {'daily_count': '1.0', 'unit_price': 5000}}
        res = self.client.post('/api/v1/challenges/rule-preview/', {'category': self.cafe.id, **preview}, format='json')
        self.assertFalse(res.data['ranges']['max_count']['available'])
        self.assertEqual(self.make().status_code, 400)  # 카페 규칙 챌린지
        res = self.client.post('/api/v1/challenges/rule-preview/', {'category': telecom.id, **preview}, format='json')
        self.assertTrue(res.data['ranges']['max_count']['available'])
        self.assertEqual(self.make(category=telecom.id).status_code, 201)
        # 다른 사람(기본값: 통신·구독)은 카페 규칙 챌린지에 그대로 참여·생성 가능
        self.client.force_authenticate(self.friend)
        self.assertEqual(self.make().status_code, 201)

    def test_medical_is_never_a_saving_target(self):
        """의료·병원(줄이지 않는 지출)은 고정비를 비워 둬도 규칙 계산·규칙 챌린지가 막힘 (12/22)"""
        from ledger.models import Category
        medical = Category.objects.create(code='medical', name='의료·병원')
        self.owner.fixed_cost_codes = []
        self.owner.save(update_fields=['fixed_cost_codes'])
        res = self.client.post('/api/v1/challenges/rule-preview/', {
            'category': medical.id, 'start': self.day(-6), 'end': self.day(0),
            'quick': {'daily_count': '1.0', 'unit_price': 10000}}, format='json')
        self.assertTrue(all(not r['available'] and '꼭 필요한 지출' in r['reason'] for r in res.data['ranges'].values()))
        self.assertEqual(self.make(category=medical.id).status_code, 400)

    def test_create_requires_category_today_start_and_short_description(self):
        from challenges.models import Challenge
        plain = {'title': '배달 줄이기', 'what': '배달 주 1회', 'category': self.cafe.id, 'target_amount': 30000,
                 'start_on': self.day(0), 'end_on': self.day(6)}
        url = '/api/v1/challenges/'
        res = self.client.post(url, {**plain, 'category': None}, format='json')
        self.assertEqual((res.status_code, str(res.data['category'][0])), (400, '카테고리를 골라 주세요.'))
        self.assertEqual(self.client.post(url, {k: v for k, v in plain.items() if k != 'category'},
                                          format='json').status_code, 400)
        res = self.client.post(url, {**plain, 'start_on': self.day(-1)}, format='json')
        self.assertEqual((res.status_code, list(res.data)), (400, ['start_on']))
        self.assertEqual(self.client.post(url, {**plain, 'description': 'x' * 2001}, format='json').status_code, 400)
        self.assertEqual(self.client.post(url, {**plain, 'description': 'x' * 2000}, format='json').status_code, 201)

        # 예전 '전체'(카테고리 없음)·이미 시작한 챌린지: 다른 칸만 바꾸면 그대로 저장, 카테고리를 비우거나 시작일을 과거로 옮기면 400
        old = Challenge.objects.create(creator=self.owner, title='옛 챌린지', what='x',
                                       start_on=self.today - self.td(days=3), end_on=self.today + self.td(days=3))
        detail = f'{url}{old.id}/'
        self.assertEqual(self.client.patch(detail, {'is_recruiting': False}, format='json').status_code, 200)
        self.assertEqual(self.client.patch(detail, {'title': '새 이름', 'start_on': str(old.start_on)},
                                           format='json').status_code, 200)
        self.assertEqual(self.client.patch(detail, {'category': None}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(detail, {'start_on': self.day(-4)}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(detail, {'category': self.cafe.id}, format='json').status_code, 200)

    def test_rule_cannot_change_after_create(self):
        cid = self.make().data['id']
        url = f'/api/v1/challenges/{cid}/'
        self.assertEqual(self.client.patch(url, {'rule_value': 2000}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'rule_type': 'max_count'}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'title': '새 이름', 'rule_value': 3000}, format='json').status_code, 200)

    def test_preview_scales_saving_to_challenge_days(self):
        from datetime import date

        from ledger.models import Expense
        for d in range(1, 18):
            for _ in range(2):
                Expense.objects.create(user=self.owner, category=self.cafe, title='x', amount=5000, spent_on=date(2026, 12, d))
        body = {'category': self.cafe.id, 'start': '2026-12-01', 'end': '2026-12-17',
                'rule_type': 'max_unit_price', 'rule_value': 3000, 'challenge_days': 14}
        result = self.client.post('/api/v1/challenges/rule-preview/', body, format='json').data['result']
        self.assertEqual((result['saving'], result['challenge_days'], result['challenge_saving']), (68000, 14, 56000))
        body['challenge_days'] = 10
        self.assertEqual(self.client.post('/api/v1/challenges/rule-preview/', body, format='json').status_code, 400)

    # ---------------------------------------------------------------- 기록
    def test_success_boundary_and_delete(self):
        cid = self.started()
        self.assertEqual(self.put(cid, -2, 3000).status_code, 201)
        self.assertEqual(self.put(cid, -1, 3001).status_code, 201)
        res = self.put(cid, 0, 0)
        self.assertEqual(res.status_code, 201)
        self.assertTrue(res.data['success'])
        data = self.client.get(f'/api/v1/challenges/{cid}/logs/').data
        self.assertEqual([(r['value'], r['success']) for r in data['records']], [(3000, True), (3001, False), (0, True)])
        s = data['summary']
        # 기록 가능: 5일 전 ~ 오늘 = 6일, 전체 기록 가능 일수 = 14일
        self.assertEqual((s['success_days'], s['failed_days'], s['missing_days'], s['total_days']), (2, 1, 3, 14))
        self.assertEqual(s['progress'], round(2 / 14, 4))

        self.assertEqual(self.put(cid, -1, 2500).status_code, 200)  # 같은 날 다시 저장 = 수정
        self.assertEqual(self.client.delete(f'/api/v1/challenges/{cid}/logs/{self.day(-2)}/').status_code, 204)
        self.assertEqual(self.client.delete(f'/api/v1/challenges/{cid}/logs/{self.day(-2)}/').status_code, 404)
        s = self.client.get(f'/api/v1/challenges/{cid}/logs/').data['summary']
        self.assertEqual((s['success_days'], s['failed_days'], s['missing_days']), (2, 0, 4))

    def test_date_rules(self):
        cid = self.started()
        self.assertEqual(self.put(cid, 1, 0).status_code, 400)    # 미래
        self.assertEqual(self.put(cid, -6, 0).status_code, 400)   # 시작 전
        self.assertEqual(self.client.put(f'/api/v1/challenges/{cid}/logs/2026-13-01/', {'value': 0}, format='json').status_code, 400)
        ended = self.started(start_offset=-20, days=7)            # 13일 전에 끝난 챌린지
        self.assertEqual(self.put(ended, -14, 0).status_code, 400)

    def test_late_joiner_records_from_join_day(self):
        cid = self.started()
        self.client.force_authenticate(self.friend)
        self.assertEqual(self.client.post(f'/api/v1/challenges/{cid}/members/').status_code, 201)
        self.assertEqual(self.put(cid, -1, 0).status_code, 400)   # 가입 전 날짜
        self.assertEqual(self.put(cid, 0, 0).status_code, 201)
        s = self.client.get(f'/api/v1/challenges/{cid}/logs/').data['summary']
        self.assertEqual((s['first_day'], s['total_days'], s['success_days'], s['missing_days']), (self.day(0), 9, 1, 0))

    def test_permissions_and_ownership(self):
        cid = self.started()
        self.assertEqual(self.put(cid, 0, 1000).status_code, 201)
        self.client.force_authenticate(self.stranger)
        self.assertEqual(self.client.get(f'/api/v1/challenges/{cid}/logs/').status_code, 403)
        self.assertEqual(self.put(cid, 0, 0).status_code, 403)
        self.client.force_authenticate(self.friend)
        self.client.post(f'/api/v1/challenges/{cid}/members/')
        self.assertEqual(self.client.get(f'/api/v1/challenges/{cid}/logs/').data['records'], [])  # 남의 기록은 안 보임
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(f'/api/v1/challenges/{cid}/logs/').status_code, 401)

        self.client.force_authenticate(self.owner)
        from challenges.models import Challenge, Membership
        plain = Challenge.objects.create(creator=self.owner, title='목표 없는 옛 챌린지', what='w', category=self.cafe,
                                         start_on=self.today, end_on=self.today + self.td(days=3))
        Membership.objects.create(challenge=plain, user=self.owner)
        self.assertFalse(self.client.get(f'/api/v1/challenges/{plain.id}/').data['has_calendar'])
        self.assertEqual(self.client.get(f'/api/v1/challenges/{plain.id}/logs/').status_code, 404)
        self.assertEqual(self.client.patch(f'/api/v1/challenges/{plain.id}/', {'title': '새 이름'},
                                           format='json').status_code, 200)

    def test_value_limits_and_month_filter(self):
        cid = self.started(rule_type='max_count', rule_value=1)
        self.assertEqual(self.put(cid, 0, 101).status_code, 400)
        self.assertEqual(self.put(cid, 0, -1).status_code, 400)
        self.assertEqual(self.put(cid, 0, 2).status_code, 201)
        res = self.client.get(f'/api/v1/challenges/{cid}/logs/', {'month': self.today.strftime('%Y-%m')})
        self.assertEqual(res.data['rule']['value_label'], '그날 결제 횟수 (회)')
        self.assertIn(self.day(0), [r['date'] for r in res.data['records']])
        self.assertEqual(self.client.get(f'/api/v1/challenges/{cid}/logs/', {'month': '2026-13'}).status_code, 400)

    # ---------------------------------------------------------------- 직접 만든 챌린지(목표)의 성공 캘린더
    def goal_challenge(self, **goal):
        return self.started(rule_type='', rule_value=None, what='커피 줄이기', **goal)

    def results(self, cid):
        data = self.client.get(f'/api/v1/challenges/{cid}/logs/').data
        return [r['success'] for r in data['records']], data

    def test_goal_calendar_per_day(self):
        cid = self.goal_challenge(target_count=1, target_count_unit='day')
        self.assertTrue(self.client.get(f'/api/v1/challenges/{cid}/').data['has_calendar'])
        for offset, value in [(-3, 1), (-2, 2), (-1, 0)]:
            self.assertEqual(self.put(cid, offset, value).status_code, 201)
        success, data = self.results(cid)
        self.assertEqual(success, [True, False, True])
        self.assertEqual(data['rule'], {'type': 'max_count', 'value': 1, 'span': 'day', 'text': '카페·간식 하루 1회 이하',
                                        'value_label': '그날 결제 횟수 (회)', 'value_max': 100})
        self.assertIsNone(data['summary']['usage'])

    def test_goal_calendar_per_week(self):
        """일주일 목표: 시작일부터 7일씩 묶어 그날까지 더한 횟수로 판정, 다음 주는 0부터"""
        from datetime import datetime, time

        from django.utils import timezone

        from challenges.models import Membership
        cid = self.goal_challenge(start_offset=-8, target_count=2, target_count_unit='week')
        joined = timezone.make_aware(datetime.combine(self.today - self.td(days=8), time(9)))
        Membership.objects.filter(challenge_id=cid).update(joined_at=joined)
        for offset, value in [(-8, 1), (-6, 1), (-3, 1), (-1, 2)]:  # 첫 주 3회, 둘째 주 2회
            self.put(cid, offset, value)
        success, data = self.results(cid)
        self.assertEqual(success, [True, True, False, True])
        self.assertEqual(data['summary']['usage'], {'span': 'week', 'used': 2, 'limit': 2})
        # 앞날을 고치면 뒷날 판정도 함께 바뀜
        self.put(cid, -8, 0)
        self.assertEqual(self.results(cid)[0], [True, True, True, True])

    def test_goal_calendar_total_amount_and_ledger(self):
        from ledger.models import Expense
        cid = self.goal_challenge(target_amount=10000)
        self.assertEqual(self.put(cid, -3, 6000).data['success'], True)
        for amount in (3000, 2000):
            Expense.objects.create(user=self.owner, category=self.cafe, title='x', amount=amount,
                                   spent_on=self.today - self.td(days=1))
        ledger = self.client.get(f'/api/v1/challenges/{cid}/logs/{self.day(-1)}/ledger/').data
        self.assertEqual((ledger['value'], ledger['success']), (5000, False))  # 6,000 + 5,000 > 10,000
        self.assertEqual(self.put(cid, -1, 5000).data['success'], False)
        self.assertEqual(self.results(cid)[1]['summary']['usage'], {'span': 'total', 'used': 11000, 'limit': 10000})

    def test_recorded_challenge_keeps_its_basis(self):
        """기록이 있으면 판정 기준(카테고리·시작일·목표)은 못 바꾸고 이름·종료일은 바꿀 수 있음"""
        from ledger.models import Category
        other = Category.objects.create(code='delivery', name='배달')
        cid = self.goal_challenge(target_amount=10000)
        url = f'/api/v1/challenges/{cid}/'
        self.assertFalse(self.client.get(url).data['has_logs'])
        self.assertEqual(self.client.patch(url, {'target_amount': 12000}, format='json').status_code, 200)
        self.put(cid, 0, 1000)
        self.assertTrue(self.client.get(url).data['has_logs'])
        for change in ({'target_amount': 20000}, {'category': other.id}, {'start_on': self.day(0)},
                       {'target_amount': None, 'target_count': 1, 'target_count_unit': 'day'}):
            self.assertEqual(self.client.patch(url, change, format='json').status_code, 400, change)
        self.assertEqual(self.client.patch(url, {'title': '새 이름', 'target_amount': 12000, 'end_on': self.day(20)},
                                           format='json').status_code, 200)

    def test_rule_challenge_category_is_fixed(self):
        from ledger.models import Category
        other = Category.objects.create(code='delivery', name='배달')
        url = f"/api/v1/challenges/{self.make().data['id']}/"
        res = self.client.patch(url, {'category': other.id}, format='json')
        self.assertEqual((res.status_code, list(res.data)), (400, ['category']))
        self.assertEqual(self.client.patch(url, {'target_count': 2, 'target_count_unit': 'day'}, format='json').status_code, 400)
        res = self.client.patch(url, {'category': self.cafe.id, 'title': '새 이름', 'target_amount': None,
                                      'target_count': None, 'target_count_unit': ''}, format='json')
        self.assertEqual((res.status_code, res.data['target_text']), (200, '카페·간식 결제 1건 3,000원 이하'))


class CommunityFixtureTests(APITestCase):
    """loaddata community_sample: 명세 F1303 '데이터 일부를 fixture 로 포함'"""

    def test_load_and_read(self):
        from django.core.management import call_command

        from challenges.logs import goal
        from challenges.models import Challenge, ChallengeComment, ChallengeLog, ChallengePost, Membership
        call_command('loaddata', 'categories', 'community_sample', verbosity=0)
        call_command('loaddata', 'community_sample', verbosity=0)  # 다시 넣어도 겹치지 않음
        users = User.objects.filter(username__startswith='moim_')
        self.assertEqual(users.count(), 6)
        # 공개 저장소에 들어가므로 로그인할 수 없고 이메일도 없음
        self.assertFalse(any(u.has_usable_password() or u.email or u.is_staff for u in users))
        self.assertTrue(all(goal(c) for c in Challenge.objects.all()))
        active = set(Membership.objects.filter(left_at=None).values_list('challenge_id', 'user_id'))
        for post in ChallengePost.objects.all():  # 글은 멤버만, 시작 뒤에 씀
            self.assertIn((post.challenge_id, post.author_id), active)
            self.assertGreaterEqual(timezone.localdate(post.created_at), post.challenge.start_on)
        for log in ChallengeLog.objects.select_related('challenge'):
            self.assertIn((log.challenge_id, log.user_id), active)
            self.assertTrue(log.challenge.start_on <= log.date <= log.challenge.end_on)
        res = self.client.get('/api/v1/challenges/', {'ordering': 'popular'})
        self.assertEqual((res.status_code, res.data['count']), (200, 6))
        post = ChallengePost.objects.get(title='편의점 커피도 세나요?')
        comments = list(ChallengeComment.objects.filter(post=post).values_list('content', flat=True))
        self.assertEqual(len(comments), 2)
        self.assertEqual(self.client.get(f'/api/v1/challenges/{post.challenge_id}/posts/{post.id}/').status_code, 200)


class SoloLeavePrivateTests(APITestCase):
    """혼자 하기, 모임 나가기(left_at), 비공개 메모, 모임 글 좋아요, 글 본문 공통 상한"""

    def setUp(self):
        from datetime import timedelta

        from django.utils import timezone
        today = timezone.localdate()
        self.dates = {'start_on': str(today - timedelta(days=2)), 'end_on': str(today + timedelta(days=11))}
        self.owner = User.objects.create_user('s-owner', password='x', nickname='방장')
        self.friend = User.objects.create_user('s-friend', password='x', nickname='친구')
        self.stranger = User.objects.create_user('s-stranger', password='x', nickname='남')
        self.client.force_authenticate(self.owner)
        self.team = create_backdated(self.client, challenge_body(**self.dates, max_members=3)).data['id']

    def as_user(self, user):
        self.client.force_authenticate(user)
        return self.client

    def members_url(self, cid=None):
        return f'/api/v1/challenges/{cid or self.team}/members/'

    def test_solo_challenge(self):
        res = create_backdated(self.client, challenge_body(**self.dates, title='혼자 커피',
                                                           is_solo=True, is_recruiting=True, max_members=5))
        self.assertEqual(res.status_code, 201, res.data)
        solo = res.data
        self.assertEqual((solo['is_solo'], solo['is_recruiting'], solo['max_members']), (True, False, 1))
        # 목록: 만든 사람에게만, 다른 사람은 참여 불가
        titles = lambda user: [c['title'] for c in self.as_user(user).get('/api/v1/challenges/').data['results']]
        self.assertIn('혼자 커피', titles(self.owner))
        self.assertNotIn('혼자 커피', titles(self.friend))
        self.assertEqual(self.as_user(self.friend).post(self.members_url(solo['id'])).status_code, 404)  # 남의 혼자 하기 챌린지는 보이지 않음
        # 혼자 하기도 같은 게시판 (12/19 회의): 공개 글로 저장되지만 혼자 하는 동안은 만든 사람만 봄
        posts_url = f"/api/v1/challenges/{solo['id']}/posts/"
        with mock.patch('challenges.services.call_ai', return_value={'related': True, 'reason': '인증'}):
            post = self.as_user(self.owner).post(posts_url, {'title': '1일차', 'content': '오늘은 참음'},
                                                 format='json').data
        self.assertFalse(post['is_private'])
        self.assertEqual(len(self.as_user(self.owner).get(posts_url).data['results']), 1)
        self.assertEqual(self.as_user(self.friend).get(posts_url).data['results'], [])
        self.assertEqual(self.as_user(self.friend).get(f"{posts_url}{post['id']}/").status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(posts_url).data['results'], [])
        # 함께하기(모집)로 바꾸면 공개
        self.as_user(self.owner).patch(f"/api/v1/challenges/{solo['id']}/", {'is_solo': False}, format='json')
        self.assertEqual(len(self.as_user(self.friend).get(posts_url).data['results']), 1)

    def test_switch_to_solo_only_without_other_members(self):
        url = f'/api/v1/challenges/{self.team}/'
        self.as_user(self.friend).post(self.members_url())
        self.assertEqual(self.as_user(self.owner).patch(url, {'is_solo': True}, format='json').status_code, 400)
        self.as_user(self.friend).delete(self.members_url())
        res = self.as_user(self.owner).patch(url, {'is_solo': True}, format='json')
        self.assertEqual((res.status_code, res.data['max_members'], res.data['is_recruiting']), (200, 1, False))
        res = self.client.patch(url, {'is_solo': False}, format='json')
        self.assertEqual((res.data['max_members'], res.data['is_recruiting']), (None, True))

    def test_leave_keeps_history_and_rejoin_reactivates(self):
        from .models import ChallengePost, Membership
        self.as_user(self.friend).post(self.members_url())
        with mock.patch('challenges.services.call_ai', return_value={'related': True, 'reason': ''}):
            self.client.post(f'/api/v1/challenges/{self.team}/posts/', {'title': '인증', 'content': '1일차'},
                             format='json')
        self.assertEqual(self.client.delete(self.members_url()).status_code, 204)
        self.assertEqual(self.client.delete(self.members_url()).status_code, 404)
        membership = Membership.objects.get(challenge_id=self.team, user=self.friend)
        self.assertIsNotNone(membership.left_at)
        self.assertEqual(ChallengePost.objects.filter(author=self.friend).count(), 1)  # 글은 남음
        detail = self.client.get(f'/api/v1/challenges/{self.team}/').data
        self.assertEqual((detail['member_count'], detail['is_member']), (1, False))
        self.assertEqual(len(self.client.get(self.members_url()).data), 1)
        self.assertEqual(self.client.post(f'/api/v1/challenges/{self.team}/posts/',
                                          {'title': 't', 'content': 'c'}, format='json').status_code, 403)
        joined = [c['id'] for c in self.client.get('/api/v1/challenges/?joined=true').data['results']]
        self.assertNotIn(self.team, joined)
        # 다시 참여하면 같은 행을 되살림
        old_joined = membership.joined_at
        self.assertEqual(self.client.post(self.members_url()).status_code, 201)
        membership.refresh_from_db()
        self.assertIsNone(membership.left_at)
        self.assertGreater(membership.joined_at, old_joined)
        self.assertEqual(Membership.objects.filter(challenge_id=self.team, user=self.friend).count(), 1)
        self.assertEqual(self.as_user(self.owner).delete(self.members_url()).status_code, 400)  # 방장은 못 나감

    def test_left_member_frees_seat(self):
        self.as_user(self.owner).patch(f'/api/v1/challenges/{self.team}/', {'max_members': 2}, format='json')
        self.as_user(self.friend).post(self.members_url())
        self.assertEqual(self.as_user(self.stranger).post(self.members_url()).status_code, 400)  # 정원 참
        self.as_user(self.friend).delete(self.members_url())
        self.assertEqual(self.as_user(self.stranger).post(self.members_url()).status_code, 201)

    def test_private_memo_is_only_for_author(self):
        self.as_user(self.friend).post(self.members_url())
        posts = f'/api/v1/challenges/{self.team}/posts/'
        with mock.patch('challenges.services.call_ai') as ai:
            memo = self.client.post(posts, {'title': '내 메모', 'content': '비밀', 'is_private': True},
                                    format='json').data
        ai.assert_not_called()
        mid = memo['id']
        self.assertEqual(memo['relevance'], 'unknown')
        self.assertEqual([p['id'] for p in self.client.get(posts).data['results']], [mid])
        for user in (self.owner, self.stranger):
            self.as_user(user)
            self.assertEqual(self.client.get(posts).data['results'], [])
            self.assertEqual(self.client.get(f'{posts}{mid}/').status_code, 404)
            self.assertEqual(self.client.get(f'{posts}{mid}/comments/').status_code, 404)
            self.assertEqual(self.client.post(f'{posts}{mid}/likes/').status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(f'{posts}{mid}/').status_code, 404)
        self.as_user(self.friend)
        self.assertEqual(self.client.post(f'{posts}{mid}/comments/', {'content': 'x'}).status_code, 400)
        self.assertEqual(self.client.post(f'{posts}{mid}/likes/').status_code, 400)
        self.assertEqual(self.client.patch(f'{posts}{mid}/', {'is_private': False}, format='json').status_code, 400)
        # RAG 색인에서 제외
        from coach.rag import _documents
        self.assertNotIn(('challenge_post', mid), _documents())

    def test_post_likes(self):
        posts = f'/api/v1/challenges/{self.team}/posts/'
        with mock.patch('challenges.services.call_ai', return_value={'related': True, 'reason': ''}):
            pid = self.client.post(posts, {'title': '팁', 'content': '텀블러'}, format='json').data['id']
        url = f'{posts}{pid}/likes/'
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(url).status_code, 401)
        self.as_user(self.stranger)  # 비참여자도 공개 글에 좋아요 가능
        self.assertEqual(self.client.post(url).data['like_count'], 1)
        self.assertEqual(self.client.post(url).status_code, 409)
        row = self.client.get(posts).data['results'][0]
        self.assertEqual((row['like_count'], row['is_liked']), (1, True))
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertEqual(self.client.post(f'{posts}999/likes/').status_code, 404)

    def test_post_length_limit(self):
        from common.limits import MAX_POST_LENGTH
        posts = f'/api/v1/challenges/{self.team}/posts/'
        with mock.patch('challenges.services.call_ai', return_value={'related': True, 'reason': ''}):
            ok = self.client.post(posts, {'title': 't', 'content': 'a' * MAX_POST_LENGTH}, format='json')
            too_long = self.client.post(posts, {'title': 't', 'content': 'a' * (MAX_POST_LENGTH + 1)}, format='json')
            blank = self.client.post(posts, {'title': 't', 'content': '   '}, format='json')
        self.assertEqual((ok.status_code, too_long.status_code, blank.status_code), (201, 400, 400))


class MbtiRecommendTests(APITestCase):
    """추천에 소비 MBTI 반영: 가계부와 겹치는 카테고리 먼저, 그다음 가계부·MBTI 번갈아"""

    def setUp(self):
        from ledger.models import Category, Expense
        from surveys.models import SpendingType
        self.cats = {code: Category.objects.create(code=code, name=name) for code, name in
                     [('cafe', '카페·간식'), ('eating_out', '외식'), ('culture', '문화·여가'), ('transport', '교통')]}
        self.owner = User.objects.create_user('owner', password='x', nickname='방장')
        self.user = User.objects.create_user('me', password='x', nickname='나')
        self.client.force_authenticate(self.owner)
        self.ids = {}
        for code in self.cats:
            body = challenge_body(title=code, category=self.cats[code].id, max_members=None)
            res = self.client.post('/api/v1/challenges/', body, format='json')
            self.assertEqual(res.status_code, 201, res.data)
            self.ids[code] = res.data['id']
        today = timezone.localdate()
        Expense.objects.create(user=self.user, category=self.cats['transport'], title='버스', amount=9000, spent_on=today)
        Expense.objects.create(user=self.user, category=self.cats['cafe'], title='커피', amount=5000, spent_on=today)
        self.type = SpendingType.objects.create(code='PEX', name='특별한 하루 예약하는 고양이')
        self.client.force_authenticate(self.user)

    def rows(self):
        res = self.client.get('/api/v1/recommendations/challenges/?limit=3')
        self.assertEqual(res.status_code, 200)
        return [(row['title'], row['reason']) for row in res.data]

    def test_without_type_uses_ledger_only(self):
        rows = self.rows()
        self.assertEqual([t for t, _ in rows[:2]], ['transport', 'cafe'])
        self.assertIn("'교통'에 9,000원", rows[0][1])

    def test_type_mixes_in(self):
        self.user.spending_type = self.type
        self.user.save()
        rows = self.rows()
        # 카페: 가계부 + PEX 둘 다 → 맨 앞, 그다음 가계부(교통)·MBTI(외식) 번갈아
        self.assertEqual([t for t, _ in rows], ['cafe', 'transport', 'eating_out'])
        self.assertIn("'특별한 하루 예약하는 고양이' 유형에 맞는", rows[0][1])
        self.assertEqual(rows[2][1], "'특별한 하루 예약하는 고양이' 유형에 추천하는 외식 챌린지예요.")


class PostImageTests(APITestCase):
    """게시글 사진 (12/22): 글 하나에 10장까지, 긴 쪽 1280px JPEG로 다시 저장(EXIF 제거), 수정으로 더하기·지우기"""

    def setUp(self):
        import shutil
        import tempfile
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=self.media)
        override.enable()
        self.addCleanup(override.disable)
        self.owner = User.objects.create_user('owner', password='x', nickname='방장')
        self.other = User.objects.create_user('other', password='x', nickname='남')
        self.client.force_authenticate(self.owner)
        self.cid = self.client.post('/api/v1/challenges/', challenge_body(), format='json').data['id']
        self.url = f'/api/v1/challenges/{self.cid}/posts/'
        self.ai = mock.patch('challenges.services.call_ai', return_value={'related': True, 'reason': '인증'})
        self.call_ai = self.ai.start()
        self.addCleanup(self.ai.stop)

    def image(self, size=(600, 300), fmt='JPEG', name='a.jpg', exif=False):
        import io

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        buf = io.BytesIO()
        extra = {}
        if exif:
            data = Image.Exif()
            data[0x010F] = '촬영 기기'  # Make
            data[0x8825] = {1: 'N', 2: (37.0, 33.0, 0.0)}  # GPS (위도)
            extra['exif'] = data
        Image.new('RGB', size, (30, 120, 200)).save(buf, fmt, **extra)
        return SimpleUploadedFile(name, buf.getvalue())

    def stored(self):
        import os
        folder = os.path.join(self.media, 'challenge_posts')
        return sorted(os.listdir(folder)) if os.path.isdir(folder) else []

    def create(self, images, **extra):
        body = {'title': '3일차 인증', 'content': '텀블러로 아꼈어요', 'images': images, **extra}
        return self.client.post(self.url, body, format='multipart')

    def test_create_with_photos_resizes_and_drops_exif(self):
        import os

        from PIL import Image
        res = self.create([self.image((3000, 1000), exif=True), self.image(fmt='PNG', name='b.png')])
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(len(res.data['images']), 2)
        self.assertTrue(res.data['images'][0]['url'].startswith('http://testserver/media/challenge_posts/'))
        first = Image.open(os.path.join(self.media, 'challenge_posts', res.data['images'][0]['url'].rsplit('/', 1)[1]))
        self.assertEqual((first.format, first.size), ('JPEG', (1280, 427)))   # 긴 쪽 1280px
        self.assertEqual(len(first.getexif()), 0)                               # 촬영 기기·위치 정보 없음
        self.assertEqual(len(self.stored()), 2)
        # 목록·상세에도 사진이 순서대로
        listed = self.client.get(self.url).data['results'][0]['images']
        self.assertEqual([i['id'] for i in listed], [i['id'] for i in res.data['images']])

    def test_too_many_or_broken_photos_save_nothing_and_skip_ai(self):
        from challenges.models import ChallengePost
        res = self.create([self.image() for _ in range(11)])
        self.assertEqual(res.status_code, 400)
        self.assertIn('10장까지', str(res.data['images']))
        from django.core.files.uploadedfile import SimpleUploadedFile
        res = self.create([self.image(), SimpleUploadedFile('x.jpg', b'not an image')])
        self.assertEqual(res.status_code, 400)
        self.assertIn('2번째 사진', str(res.data['images']))
        self.assertFalse(ChallengePost.objects.exists())
        self.assertEqual(self.stored(), [])
        self.call_ai.assert_not_called()   # 사진 문제는 AI 를 부르기 전에 막음
        self.assertEqual(self.create([self.image() for _ in range(10)]).status_code, 201)

    def test_private_memo_and_text_only_posts_still_work(self):
        res = self.create([self.image()], is_private='true')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertTrue(res.data['is_private'])
        self.assertEqual(len(res.data['images']), 1)
        res = self.client.post(self.url, {'title': '글만', 'content': '사진 없음'}, format='json')
        self.assertEqual((res.status_code, res.data['images']), (201, []))

    def test_update_adds_and_removes_photos(self):
        post = self.create([self.image(), self.image(), self.image()]).data
        detail = f"{self.url}{post['id']}/"
        first, second, third = (i['id'] for i in post['images'])
        with self.captureOnCommitCallbacks(execute=True):
            res = self.client.patch(detail, {'remove_images': [second], 'images': [self.image()]}, format='multipart')
        self.assertEqual(res.status_code, 200, res.data)
        ids = [i['id'] for i in res.data['images']]
        self.assertEqual(ids[:2], [first, third])   # 남은 사진 순서 그대로, 새 사진은 뒤에
        self.assertEqual(len(ids), 3)
        self.assertEqual(len(self.stored()), 3)     # 지운 사진 파일도 지움
        self.call_ai.assert_called_once()           # 사진만 바꾸면 AI 를 다시 부르지 않음 (글 쓸 때 1번)
        # 10장을 넘기거나, 다른 글의 사진을 지우려 하면 400
        res = self.client.patch(detail, {'images': [self.image() for _ in range(8)]}, format='multipart')
        self.assertEqual(res.status_code, 400)
        other_post = self.create([self.image()]).data
        res = self.client.patch(detail, {'remove_images': [other_post['images'][0]['id']]}, format='multipart')
        self.assertEqual(res.status_code, 400)
        # 글을 쓴 사람만 고칠 수 있음
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.patch(detail, {'images': [self.image()]}, format='multipart').status_code, 403)

    def test_deleting_post_deletes_files(self):
        post = self.create([self.image(), self.image()]).data
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.client.delete(f"{self.url}{post['id']}/").status_code, 204)
        self.assertEqual(self.stored(), [])
