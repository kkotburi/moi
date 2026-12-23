import json
from datetime import date, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase

from challenges.models import Challenge, ChallengePost
from common.ai import AIUnavailable
from ledger.models import Category, Expense
from prices.models import GoodPriceShop, ShopMenu

from . import agent, rag, recommend
from .models import AgentRun, Embedding

User = get_user_model()

# 가짜 임베딩: 단어가 들어 있으면 그 칸이 1 → 같은 단어가 있는 글끼리 가까움
WORDS = ['배달', '커피', '등산', '장보기']


def fake_vector(text):
    return [1.0 if word in text else 0.0 for word in WORDS] + [0.01]


def fake_ai(responses):
    """/chat 은 준비한 응답을 차례로, /embed 는 가짜 벡터를 돌려주는 call_ai"""
    queue = list(responses)
    calls = []

    def call(path, payload, timeout=None):
        calls.append((path, payload))
        if path == '/embed':
            return {'model': 'fake', 'vectors': [fake_vector(t) for t in payload['texts']],
                    'usage': {'total_tokens': len(payload['texts'])}}
        return queue.pop(0)
    return call, calls


def tool_call(name, args, call_id='c1'):
    return {'id': call_id, 'type': 'function', 'function': {'name': name, 'arguments': json.dumps(args)}}


def reply(content='', tool_calls=(), tokens=100):
    return {'content': content, 'tool_calls': list(tool_calls),
            'usage': {'prompt_tokens': tokens, 'completion_tokens': 10, 'total_tokens': tokens + 10}}


class Fixture(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user('me', password='x', nickname='나', household_size=1)
        self.other = User.objects.create_user('other', password='x', nickname='남')
        self.eating = Category.objects.create(code='eating_out', name='외식')
        today = timezone.localdate()
        Expense.objects.create(user=self.user, category=self.eating, title='점심', amount=12000, spent_on=today)
        Expense.objects.create(user=self.user, category=self.eating, title='저녁', amount=18000, spent_on=today,
                               is_planned=False)
        Expense.objects.create(user=self.other, category=self.eating, title='남의 지출', amount=999000, spent_on=today)


class ToolTests(Fixture):
    def test_bad_tool_and_arguments_do_not_crash(self):
        ctx = agent.Context()
        for name, arguments in [('delete_everything', '{}'), ('search_products', 'not json'), ('search_products', '{}')]:
            self.assertIn('error', agent.run_tool(self.user, ctx, name, arguments))

    def test_user_cannot_be_chosen_by_ai(self):
        """AI 가 다른 사용자를 지정해도 무시 (허용된 인자만 전달)"""
        seen = {}
        spec = {'fn': lambda user, ctx, **args: seen.update(user=user, args=args) or {}, 'parameters': {'query': {}},
                'required': []}
        with mock.patch.dict('coach.agent.TOOLS', {'spy': spec}):
            agent.run_tool(self.user, agent.Context(), 'spy', json.dumps({'query': 'a', 'user': 'other'}))
        self.assertEqual(seen, {'user': self.user, 'args': {'query': 'a'}})

    def test_find_cheap_restaurants(self):
        cheap = GoodPriceShop.objects.create(name='싼집', sido='경상북도', sigungu='구미시', business_type='한식',
                                             address='구미시 어딘가', base_date=date(2026, 9, 30))
        ShopMenu.objects.create(shop=cheap, name='김치찌개', price=7000, order=1)
        pricey = GoodPriceShop.objects.create(name='비싼집', sido='경상북도', sigungu='구미시', business_type='한식',
                                              address='구미시 저기', base_date=date(2026, 9, 30))
        ShopMenu.objects.create(shop=pricey, name='정식', price=12000, order=1)
        out = agent.run_tool(self.user, agent.Context(), 'find_cheap_restaurants',
                             json.dumps({'region': '구미', 'max_price': 8000}))
        self.assertEqual([s['name'] for s in out['shops']], ['싼집'])
        # 지역을 안 정하면 착한가격 화면처럼 전국에서 찾음
        seoul = GoodPriceShop.objects.create(name='서울집', sido='서울특별시', sigungu='중구', business_type='한식',
                                             address='중구 어딘가', base_date=date(2026, 9, 30))
        ShopMenu.objects.create(shop=seoul, name='국밥', price=6000, order=1)
        out = agent.run_tool(self.user, agent.Context(), 'find_cheap_restaurants', '{}')
        self.assertEqual([s['name'] for s in out['shops']], ['서울집', '싼집', '비싼집'])
        # 메뉴 규칙은 주변 절약 판매처와 같음: 표기가 달라도 찾고, 잘못 적힌 값(6원)은 뺌
        ShopMenu.objects.create(shop=seoul, name='김치찌게', price=6500, order=2)
        ShopMenu.objects.create(shop=pricey, name='김치찌개', price=6, order=2)
        out = agent.run_tool(self.user, agent.Context(), 'find_cheap_restaurants', json.dumps({'food': '김치찌개'}))
        self.assertEqual([s['menus'] for s in out['shops']],
                         [[{'name': '김치찌게', 'price': 6500}], [{'name': '김치찌개', 'price': 7000}]])
        out = agent.run_tool(self.user, agent.Context(), 'find_cheap_restaurants', json.dumps({'food': '한식'}))
        self.assertEqual(len(out['shops']), 3)


class RagTests(Fixture):
    def setUp(self):
        super().setUp()
        challenge = self.challenge = Challenge.objects.create(creator=self.other, title='커피 끊기', what='커피 안 마시기',
                                             start_on=timezone.localdate(),
                                             end_on=timezone.localdate() + timedelta(days=10))
        self.delivery = ChallengePost.objects.create(challenge=challenge, author=self.other, title='배달 끊는 법',
                                                     content='배달 앱을 지웠어요')
        self.hiking = ChallengePost.objects.create(challenge=challenge, author=self.other, title='주말 산행',
                                                   content='등산 다녀옴')
        self.off_topic = ChallengePost.objects.create(challenge=challenge, author=self.other, title='배달 시킴',
                                                      content='배달 배달', relevance=ChallengePost.RELEVANCE_UNRELATED)

    def test_search_finds_similar_and_skips_unrelated(self):
        call, _ = fake_ai([])
        with mock.patch('coach.rag.call_ai', call):
            found = rag.search('배달비 아끼고 싶어요')
        self.assertEqual([f['link'] for f in found], [f'/challenges/{self.challenge.id}/posts/{self.delivery.id}'])

    def test_private_memo_and_solo_posts_are_not_searched(self):
        self.delivery.is_private = True
        self.delivery.save()
        solo = Challenge.objects.create(creator=self.other, title='혼자', what='x', is_solo=True,
                                        start_on=timezone.localdate(), end_on=timezone.localdate())
        ChallengePost.objects.create(challenge=solo, author=self.other, title='배달 일기', content='배달')
        call, _ = fake_ai([])
        with mock.patch('coach.rag.call_ai', call):
            self.assertEqual(rag.search('배달'), [])

    def test_index_follows_edits_and_deletes(self):
        call, calls = fake_ai([])
        with mock.patch('coach.rag.call_ai', call):
            rag.search('배달')
            first = len(calls)
            rag.search('배달')  # 바뀐 글이 없으면 질문만 임베딩
            self.assertEqual(len(calls), first + 1)
            self.hiking.content = '장보기 팁'
            self.hiking.save()
            deleted_id = self.delivery.id
            self.delivery.delete()
            found = rag.search('장보기')
        self.assertEqual(found[0]['link'], f'/challenges/{self.challenge.id}/posts/{self.hiking.id}')
        self.assertFalse(Embedding.objects.filter(source_id=deleted_id, source_type='challenge_post').exists())


class ChallengeRecommendationTests(APITestCase):
    """소비 패턴 분석 → 챌린지 추천 Agent (규칙 코드 + AI 선택 + 서버 검증)"""
    url = '/api/v1/coach/challenge-recommendations/'

    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user('me', password='x', nickname='나')
        self.other = User.objects.create_user('other', password='x', nickname='남')
        self.cafe = Category.objects.create(code='cafe', name='카페·간식')
        self.delivery = Category.objects.create(code='delivery', name='배달')
        self.telecom = Category.objects.create(code='telecom', name='통신')
        self.today = timezone.localdate()
        self.start = self.today - timedelta(days=29)
        rows = []
        for i in range(14):  # 카페: 매일 4,500원(충동) + 2,000원
            day = self.today - timedelta(days=i)
            rows += [Expense(user=self.user, category=self.cafe, title='라떼', amount=4500, spent_on=day,
                             is_planned=False),
                     Expense(user=self.user, category=self.cafe, title='쿠키', amount=2000, spent_on=day)]
        for i in range(3):
            rows.append(Expense(user=self.user, category=self.delivery, title='치킨', amount=20000,
                                spent_on=self.today - timedelta(days=i * 5)))
        rows.append(Expense(user=self.user, category=self.telecom, title='요금', amount=55000, spent_on=self.today))
        Expense.objects.bulk_create(rows)
        self.body = {'start': self.start.isoformat(), 'end': self.today.isoformat()}

    def post(self, user=None, body=None):
        self.client.force_authenticate(user or self.user)
        return self.client.post(self.url, body or self.body, format='json')

    def test_patterns_and_candidates_are_rule_based(self):
        from challenges.rules import build_candidates
        from ledger.patterns import analyze
        patterns = analyze(self.user, self.start, self.today)
        self.assertEqual(patterns['count'], 32)
        self.assertEqual(patterns['focus'], ['cafe', 'delivery'])  # 통신(고정비)은 제외
        cafe = patterns['categories'][0]
        self.assertEqual((cafe['amount'], cafe['median_unit'], cafe['median_daily_amount']), (91000, 3250, 6500))
        self.assertEqual(cafe['impulse_rate'], 0.6923)
        candidates = build_candidates(self.user, self.start, self.today, patterns)
        # 배달은 하루 1건이 최대라 횟수 규칙 후보가 없음, 0회(끊기) 후보는 만들지 않음
        # 줄인 결제는 대체 비용을 뺌: 카페 하루 1회 = 14건 × 3,250원 − 14건 × 500원(집 커피) = 38,500원
        # 카페 하루 4,000원 = 35,000원 − (35,000 ÷ 3,250)건 × 500원, 배달 하루 14,000원 = 18,000원 − 0.9건 × 4,000원(집밥)
        self.assertEqual([(c['id'], c['saving']) for c in candidates], [
            ('cafe:max_count:1', 38500), ('cafe:max_unit_price:2200', 32200), ('cafe:max_daily_amount:4000', 29615),
            ('delivery:max_unit_price:14000', 18000), ('delivery:max_daily_amount:14000', 14400),
        ])

    def test_medical_is_not_a_focus_category(self):
        from ledger.patterns import analyze
        medical = Category.objects.create(code='medical', name='의료·병원')
        Expense.objects.create(user=self.user, category=medical, title='치과', amount=300000, spent_on=self.today)
        patterns = analyze(self.user, self.start, self.today)
        self.assertEqual(patterns['categories'][0]['code'], 'medical')   # 가장 많이 썼지만
        self.assertTrue(patterns['categories'][0]['essential'])
        self.assertEqual(patterns['focus'], ['cafe', 'delivery'])         # 줄이기 대상에서는 빠짐

    def test_ai_picks_are_validated_and_filled_with_server_values(self):
        answer = json.dumps({
            'summary': '카페·간식에 91,000원을 써서 가장 많아요.',
            'picks': [
                {'candidate_id': 'delivery:max_daily_amount:14000', 'rank': 2, 'reason': '배달을 하루 한 번으로',
                 'tips': ['미리 장보기', '8,000원 아끼기']},
                {'candidate_id': 'cafe:max_unit_price:999', 'rank': 1, 'reason': '목록에 없는 후보'},
                {'candidate_id': 'cafe:max_unit_price:2200', 'rank': 1, 'reason': '비싼 음료만 바꾸면 돼요',
                 'tips': ['작은 사이즈']},
            ],
        }, ensure_ascii=False)
        call, calls = fake_ai([reply(tool_calls=[tool_call('find_joinable_challenges', {'category': 'cafe'})]),
                               reply(answer)])
        with mock.patch('coach.recommend.call_ai', call):
            res = self.post()
        self.assertEqual(res.status_code, 200)
        data = res.data
        self.assertEqual(data['status'], 'ok')
        self.assertTrue(data['summary_by_ai'])
        cards = data['recommendations']
        self.assertEqual([c['candidate_id'] for c in cards], ['cafe:max_unit_price:2200',
                                                              'delivery:max_daily_amount:14000'])
        self.assertEqual((cards[0]['saving'], cards[0]['rule_value']), (32200, 2200))  # 금액은 서버 값
        self.assertEqual(cards[1]['tips'], ['미리 장보기'])  # 금액이 들어간 팁은 버림
        self.assertEqual(cards[0]['request'], {'category': self.cafe.id, 'start': self.body['start'],
                                               'end': self.body['end'], 'rule_type': 'max_unit_price',
                                               'rule_value': 2200})
        self.assertEqual([s['tool'] for s in data['steps']],
                         ['analyze_spending_patterns', 'build_challenge_candidates', 'find_joinable_challenges'])
        # AI 에는 서버가 계산한 후보와 보조 도구만 보냄 (다른 사용자 데이터 없음)
        first = calls[0][1]
        self.assertIn('cafe:max_unit_price:2200', first['messages'][4]['content'])  # 서버가 넣은 후보 결과
        self.assertEqual({t['function']['name'] for t in first['tools']},
                         {'find_joinable_challenges', 'search_community_tips', 'find_cheap_restaurants',
                          'search_products'})
        run = AgentRun.objects.get(pk=data['run_id'])
        self.assertEqual((run.user, run.kind, run.status, len(run.steps)),
                         (self.user, 'challenge_recommendation', 'ok', 3))

    def test_decimal_man_won_is_shown_as_won(self):
        # '20.6만원'(= 206,000원)처럼 소수점 만 원 표기는 값은 그대로 두고 원 단위로 바꿔 보여 줌
        answer = json.dumps({'summary': '30일 동안 20.6만원을 썼고, 카페·간식이 9.1만 원이에요.', 'picks': [
            {'candidate_id': 'cafe:max_count:1', 'rank': 1, 'reason': '횟수만 줄여요'}]}, ensure_ascii=False)
        call, _ = fake_ai([reply(answer)])
        with mock.patch('coach.recommend.call_ai', call):
            data = self.post().data
        self.assertTrue(data['summary_by_ai'])
        self.assertEqual(data['summary'], '30일 동안 206,000원을 썼고, 카페·간식이 91,000원이에요.')

    def test_decimal_rate_is_shown_as_percent(self):
        # 도구 결과의 비율(0.8232)을 그대로 옮겨 쓰면 퍼센트로 바꿈 (12/22 점검)
        answer = json.dumps({'summary': '충동 소비가 0.39 정도예요.', 'picks': [
            {'candidate_id': 'cafe:max_count:1', 'rank': 1, 'reason': '충동률이 높아(0.8232) 효과적이에요.',
             'tips': ['충동률 0.5 넘는 날은 쉬어요']}]}, ensure_ascii=False)
        call, _ = fake_ai([reply(answer)])
        with mock.patch('coach.recommend.call_ai', call):
            data = self.post().data
        self.assertEqual(data['summary'], '충동 소비가 39% 정도예요.')
        self.assertEqual(data['recommendations'][0]['reason'], '충동률이 높아(82%) 효과적이에요.')
        self.assertEqual(data['recommendations'][0]['tips'], ['충동률 50% 넘는 날은 쉬어요'])

    def test_invented_amounts_are_not_shown(self):
        answer = json.dumps({'summary': '한 달에 123,456원을 아낄 수 있어요.', 'picks': [
            {'candidate_id': 'cafe:max_count:1', 'rank': 1, 'reason': '5,000원 아껴요'}]}, ensure_ascii=False)
        call, _ = fake_ai([reply(f'```json\n{answer}\n```')])
        with mock.patch('coach.recommend.call_ai', call):
            data = self.post().data
        self.assertEqual(data['status'], 'ok')
        self.assertFalse(data['summary_by_ai'])
        self.assertTrue(data['summary'].startswith('30일 동안 32건, 206,000원을 썼어요.'))
        card = data['recommendations'][0]
        self.assertFalse(card['ai_written'])
        self.assertNotIn('5,000원', card['reason'])

    def test_fallback_when_ai_down_or_reply_invalid(self):
        expected = ['cafe:max_count:1', 'delivery:max_unit_price:14000', 'cafe:max_unit_price:2200']
        for side in [AIUnavailable('down'), None]:
            call, _ = fake_ai([reply('추천할게요! 카페를 줄이세요.')])
            patch = mock.patch('coach.recommend.call_ai', side_effect=side) if side else \
                mock.patch('coach.recommend.call_ai', call)
            with patch:
                res = self.post()
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.data['status'], 'fallback')
            self.assertTrue(res.data['notice'])
            self.assertNotIn('JSON', res.data['notice'])  # 내부 오류 문구는 로그에만
            self.assertEqual([c['candidate_id'] for c in res.data['recommendations']], expected)
        self.assertEqual(AgentRun.objects.filter(status='fallback').count(), 2)

    def test_insufficient_records_skip_ai(self):
        Expense.objects.create(user=self.other, category=self.cafe, title='라떼', amount=4500, spent_on=self.today)
        with mock.patch('coach.recommend.call_ai') as ai:
            data = self.post(self.other).data
        ai.assert_not_called()
        self.assertEqual(data['status'], 'insufficient')
        self.assertEqual(data['recommendations'], [])
        self.assertIn('1건', data['notice'])

    def test_api_rules(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(self.url, self.body, format='json').status_code, 401)
        self.assertEqual(self.post(body={'start': self.body['start']}).status_code, 400)
        self.assertEqual(self.post(body={'start': self.body['end'], 'end': self.body['start']}).status_code, 400)
        with mock.patch('coach.recommend.call_ai', side_effect=AIUnavailable('down')):
            run_id = self.post().data['run_id']
        self.assertEqual(AgentRun.objects.get(pk=run_id).user, self.user)

    def test_step_limit_forces_answer_without_tools(self):
        loop = [reply(tool_calls=[tool_call('find_joinable_challenges', {'category': 'cafe'}, f'c{i}')])
                for i in range(recommend.MAX_STEPS)]
        call, calls = fake_ai(loop + [reply('{}')])
        with mock.patch('coach.recommend.call_ai', call):
            self.post()
        self.assertEqual(len(calls), recommend.MAX_STEPS + 1)
        self.assertEqual(calls[-1][1]['tool_choice'], 'none')

    def test_throttle(self):
        from common.throttles import CoachThrottle
        with mock.patch('coach.recommend.call_ai', side_effect=AIUnavailable('down')), \
                mock.patch.object(CoachThrottle, 'rate', '2/day', create=True):
            codes = [self.post().status_code for _ in range(3)]
        self.assertEqual(codes, [200, 200, 429])

    def test_chat_coach_is_removed(self):
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post('/api/v1/coach/', {'message': '안녕'}, format='json').status_code, 404)
