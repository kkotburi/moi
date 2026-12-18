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
        cases = {('max_unit_price', 3000): (102000, 68000), ('max_count', 1): (85000, 85000),
                 ('max_daily_amount', 6000): (102000, 68000)}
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
        # 날짜별 min(건수, 1) × 평균 단가 4,000 → 2일 × 4,000
        self.assertEqual(self.saving('max_count', 1)['expected_cost'], 8000)
        # 날짜별 min(합계, 9000): 8000 + 9000
        self.assertEqual(self.saving('max_daily_amount', 9000)['expected_cost'], 17000)

    def test_ranges_only_allow_lower_targets(self):
        self.spend(1, 5050)
        self.spend(1, 1000)
        ranges = self.preview().data['ranges']
        self.assertEqual(ranges['max_unit_price'], {'available': True, 'min': 100, 'max': 5000, 'step': 100})
        self.assertEqual(ranges['max_count'], {'available': True, 'min': 0, 'max': 1, 'step': 1})
        self.assertEqual(ranges['max_daily_amount'], {'available': True, 'min': 0, 'max': 6000, 'step': 1000})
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

    def test_quick_fractional_count_and_rounding(self):
        quick = {'daily_count': '0.3', 'unit_price': 15000}  # 17일 × 0.3 = 5.1건
        res = self.preview(quick=quick)
        self.assertEqual(res.data['baseline']['base_cost'], 76500)
        self.assertEqual(res.data['ranges']['max_count']['max'], 0)
        result = self.saving('max_count', 0, quick=quick)
        self.assertEqual((result['expected_cost'], result['saving']), (0, 76500))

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
        return self.client.post('/api/v1/challenges/', body, format='json')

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
        self.assertEqual(self.make(rule_type='max_daily_amount', rule_value=1500).status_code, 400)
        self.assertEqual(self.make(rule_value=None).status_code, 400)
        self.assertEqual(self.make(rule_type='weekly').status_code, 400)
        self.assertEqual(self.make(rule_type='max_count', rule_value=0).status_code, 201)
        plain = {'title': '규칙 없음', 'start_on': self.day(0), 'end_on': self.day(6)}
        self.assertEqual(self.client.post('/api/v1/challenges/', plain, format='json').status_code, 400)  # what 필요
        plain['what'] = '배달 줄이기'
        self.assertEqual(self.client.post('/api/v1/challenges/', plain, format='json').status_code, 201)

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
        plain = self.client.post('/api/v1/challenges/', {'title': 'p', 'what': 'w', 'start_on': self.day(0),
                                                         'end_on': self.day(3)}, format='json').data['id']
        self.assertEqual(self.client.get(f'/api/v1/challenges/{plain}/logs/').status_code, 404)

    def test_value_limits_and_month_filter(self):
        cid = self.started(rule_type='max_count', rule_value=1)
        self.assertEqual(self.put(cid, 0, 101).status_code, 400)
        self.assertEqual(self.put(cid, 0, -1).status_code, 400)
        self.assertEqual(self.put(cid, 0, 2).status_code, 201)
        res = self.client.get(f'/api/v1/challenges/{cid}/logs/', {'month': self.today.strftime('%Y-%m')})
        self.assertEqual(res.data['rule']['value_label'], '그날 결제 횟수 (회)')
        self.assertIn(self.day(0), [r['date'] for r in res.data['records']])
        self.assertEqual(self.client.get(f'/api/v1/challenges/{cid}/logs/', {'month': '2026-13'}).status_code, 400)
