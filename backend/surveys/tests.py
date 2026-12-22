from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APITestCase

from common.ai import AIUnavailable
from ledger.models import Category, Expense

from .models import SpendingType, SurveyAxis, SurveyQuestion, SurveyResult
from .services import decide_letters, score_answers

User = get_user_model()


class SurveyTests(APITestCase):
    """테스트 안에서만 임시 축·유형·문항을 만듭니다. (실제 데이터는 아직 미정)"""

    def setUp(self):
        self.user = User.objects.create_user('u', password='x', nickname='유')
        self.client.force_authenticate(self.user)
        a1 = SurveyAxis.objects.create(order=1, name='축1', left_letter='A', right_letter='B')
        a2 = SurveyAxis.objects.create(order=2, name='축2', left_letter='C', right_letter='D')
        self.q1 = SurveyQuestion.objects.create(axis=a1, order=1, content='질문1', agree_letter='A')
        self.q2 = SurveyQuestion.objects.create(axis=a2, order=2, content='질문2', agree_letter='C')
        for code in ['AC', 'AD', 'BC', 'BD']:
            SpendingType.objects.create(code=code, name=code)

    def test_quiz(self):
        res = self.client.post('/api/v1/surveys/results/', {'answers': {str(self.q1.id): 4, str(self.q2.id): 1}},
                               format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['spending_type']['code'], 'AD')
        self.user.refresh_from_db()
        self.assertEqual(self.user.spending_type.code, 'AD')

    def test_preview_without_login_saves_nothing(self):
        self.client.force_authenticate(None)
        res = self.client.post('/api/v1/surveys/preview/', {'answers': {str(self.q1.id): 4, str(self.q2.id): 1}},
                               format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['spending_type']['code'], 'AD')
        self.assertIn('axis_scores', res.data)
        self.assertFalse(SurveyResult.objects.exists())
        res = self.client.post('/api/v1/surveys/preview/', {'answers': {str(self.q1.id): 4}}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_quiz_missing_answer(self):
        res = self.client.post('/api/v1/surveys/results/', {'answers': {str(self.q1.id): 4}}, format='json')
        self.assertEqual(res.status_code, 400)

    def test_ledger_analysis(self):
        cat = Category.objects.create(code='food', name='식비')
        Expense.objects.create(user=self.user, category=cat, title='x', amount=5000, spent_on='2026-11-03')
        with mock.patch('surveys.services.call_ai', return_value={'code': 'BC', 'reason': '이유'}):
            res = self.client.post('/api/v1/surveys/ledger-analysis/', {'start': '2026-11-01', 'end': '2026-11-30'})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['spending_type']['code'], 'BC')

    def test_ledger_analysis_sends_indicators_and_previous_result(self):
        # 같은 기준으로 판단하도록 서버가 계산한 비율과 지난 AI 결과를 함께 보냄
        cafe = Category.objects.create(code='cafe', name='카페·간식')
        shop = Category.objects.create(code='shopping', name='쇼핑·미용')
        Expense.objects.create(user=self.user, category=cafe, title='x', amount=6000, spent_on='2026-11-03',
                               is_planned=False)
        Expense.objects.create(user=self.user, category=shop, title='y', amount=4000, spent_on='2026-11-04')
        body = {'start': '2026-11-01', 'end': '2026-11-30'}
        with mock.patch('surveys.services.call_ai', return_value={'code': 'BC', 'reason': '이유'}) as call:
            self.client.post('/api/v1/surveys/ledger-analysis/', body)
            self.client.post('/api/v1/surveys/ledger-analysis/', body)
        first, second = (c.args[1] for c in call.call_args_list)
        self.assertEqual(first['indicators'], {'impulse_rate': 0.6, 'experience_rate': 0.6, 'goods_rate': 0.4,
                                               'satisfaction_rate': 1.0})
        self.assertIsNone(first['previous'])
        self.assertEqual(second['previous'], 'BC')

    def test_ledger_analysis_ai_down(self):
        cat = Category.objects.create(code='food', name='식비')
        Expense.objects.create(user=self.user, category=cat, title='x', amount=5000, spent_on='2026-11-03')
        with mock.patch('surveys.services.call_ai', side_effect=AIUnavailable('down')):
            res = self.client.post('/api/v1/surveys/ledger-analysis/', {'start': '2026-11-01', 'end': '2026-11-30'})
        self.assertEqual(res.status_code, 503)

    def test_quiz_tie_uses_first_question(self):
        # 축1에 반대 방향 문항을 더해 3:3처럼 점수가 같아지게 만든다
        a1 = self.q1.axis
        q3 = SurveyQuestion.objects.create(axis=a1, order=3, content='질문3', agree_letter='B')
        answers = {str(self.q1.id): 2, str(q3.id): 2, str(self.q2.id): 4}   # A=1+2, B=2+1 → 같음
        res = self.client.post('/api/v1/surveys/results/', {'answers': answers}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        # 첫 문항(q1, A 쪽)에 '아니다'(2) → B
        self.assertEqual(res.data['spending_type']['code'], 'BC')


class SurveyFixtureTests(TestCase):
    """실제 검사 데이터(survey fixture)가 고르게 분류되도록 짜였는지 확인합니다."""
    fixtures = ['survey']

    def test_questions_are_balanced(self):
        self.assertEqual(SurveyAxis.objects.count(), 3)
        for axis in SurveyAxis.objects.all():
            letters = list(axis.questions.values_list('agree_letter', flat=True))
            # 홀수(5개 × 3점 = 15점)라 양쪽 점수가 같을 수 없음 → 50% 가 나오지 않음
            self.assertEqual(len(letters), 5, axis.name)
            self.assertEqual({letters.count(axis.left_letter), letters.count(axis.right_letter)}, {2, 3}, axis.name)
        orders = list(SurveyQuestion.objects.values_list('order', flat=True))
        self.assertEqual(orders, list(range(1, 16)))

    def test_scores_never_tie(self):
        from random import Random
        rng = Random(1)
        ids = list(SurveyQuestion.objects.values_list('id', flat=True))
        for _ in range(50):
            _, scores = score_answers({str(i): rng.randint(1, 4) for i in ids})
            for axis in SurveyAxis.objects.all():
                self.assertNotEqual(scores[axis.left_letter], scores[axis.right_letter])

    def test_every_type_is_registered(self):
        codes = {''}
        for axis in SurveyAxis.objects.all():
            codes = {c + letter for c in codes for letter in (axis.left_letter, axis.right_letter)}
        self.assertEqual(codes, set(SpendingType.objects.values_list('code', flat=True)))

    def test_every_type_is_reachable(self):
        # 축마다 한쪽 글자 문항에 4, 반대쪽에 1로 답하면 그 글자가 나와야 한다
        from itertools import product
        axes = list(SurveyAxis.objects.all())
        questions = list(SurveyQuestion.objects.select_related('axis'))
        for picks in product(*[(a.left_letter, a.right_letter) for a in axes]):
            answers = {str(q.id): 4 if q.agree_letter in picks else 1 for q in questions}
            code, _ = score_answers(answers)
            self.assertEqual(code, ''.join(picks))


class FifteenQuestionsMigrationTests(TestCase):
    """18문항이 들어 있는 DB를 15문항으로 줄이는 마이그레이션(0003)"""
    fixtures = ['survey']

    def test_drop_and_reload(self):
        from importlib import import_module
        from django.apps import apps
        from django.core.management import call_command
        migration = import_module('surveys.migrations.0003_fifteen_questions')
        expected = list(SurveyQuestion.objects.values_list('id', 'order', 'content'))

        # 옛 18문항 상태로 되돌림: 7·9·17번 자리에 지운 문항을 다시 끼워 넣음
        kept = list(SurveyQuestion.objects.order_by('order'))
        removed = dict(zip([7, 9, 17], migration.REMOVED))
        orders = [n for n in range(1, 19) if n not in removed]
        for question, order in reversed(list(zip(kept, orders))):
            SurveyQuestion.objects.filter(pk=question.pk).update(order=order)
        for order, content in removed.items():
            SurveyQuestion.objects.create(axis=SurveyAxis.objects.first(), order=order, content=content, agree_letter='P')
        self.assertEqual(SurveyQuestion.objects.count(), 18)

        migration.drop_questions(apps, None)
        self.assertEqual(list(SurveyQuestion.objects.values_list('id', 'order', 'content')), expected)
        call_command('loaddata', 'survey', verbosity=0)   # 다시 넣어도 그대로
        self.assertEqual(SurveyQuestion.objects.count(), 15)


class MergeSocialAxisMigrationTests(TestCase):
    """4축 16유형 데이터가 있는 DB를 3축 8유형으로 합치는 마이그레이션(0002)"""

    def test_merge(self):
        from importlib import import_module
        from django.apps import apps
        from .models import SurveyResult
        merge = import_module('surveys.migrations.0002_merge_social_axis').merge_social_axis

        SurveyAxis.objects.create(order=1, name='계획', left_letter='P', right_letter='I')
        social = SurveyAxis.objects.create(order=4, name='누구와', left_letter='S', right_letter='T')
        SurveyQuestion.objects.create(axis=social, order=1, content='혼자', agree_letter='S')
        s_type = SpendingType.objects.create(code='PVXS', name='옛 S')
        t_type = SpendingType.objects.create(code='PVXT', name='옛 T')
        only_t = SpendingType.objects.create(code='IEOT', name='T만 있음')
        user = User.objects.create_user('m', password='x', nickname='m', spending_type=t_type)
        result = SurveyResult.objects.create(user=user, spending_type=t_type, source='quiz')

        merge(apps, None)

        s_type.refresh_from_db(); only_t.refresh_from_db(); user.refresh_from_db(); result.refresh_from_db()
        self.assertEqual(s_type.code, 'PVX')                     # 같은 행을 그대로 씀
        self.assertFalse(SpendingType.objects.filter(pk=t_type.pk).exists())
        self.assertEqual(only_t.code, 'IEO')                     # 짝이 없으면 남겨서 이름만 바꿈
        self.assertEqual(user.spending_type_id, s_type.pk)
        self.assertEqual(result.spending_type_id, s_type.pk)
        self.assertFalse(SurveyAxis.objects.filter(left_letter='S').exists())
        self.assertFalse(SurveyQuestion.objects.filter(axis_id=social.pk).exists())


class DecideLettersTests(APITestCase):
    """지표가 뚜렷한 축은 서버가 정하고, 애매한 축은 지난 AI 결과를 따름 (12/22 점검: 같은 가계부로 IVX → IEX)"""
    AXES = [{'left_letter': 'P', 'right_letter': 'I'}, {'left_letter': 'V', 'right_letter': 'E'},
            {'left_letter': 'X', 'right_letter': 'O'}]

    def ind(self, impulse, satisfaction, experience, goods):
        return {'impulse_rate': impulse, 'satisfaction_rate': satisfaction,
                'experience_rate': experience, 'goods_rate': goods}

    def test_clear_indicators_decide_letters(self):
        self.assertEqual(decide_letters(self.AXES, self.ind(0.5, 0.4, 0.5, 0.1), None), ['I', 'E', 'X'])
        self.assertEqual(decide_letters(self.AXES, self.ind(0.1, 0.1, 0.1, 0.3), 'IEX'), ['P', 'V', 'O'])

    def test_unclear_axis_keeps_previous_or_leaves_to_ai(self):
        unclear = self.ind(0.3, 0.2, 0.3, 0.2)   # 셋 다 경계 사이
        self.assertEqual(decide_letters(self.AXES, unclear, None), [None, None, None])
        self.assertEqual(decide_letters(self.AXES, unclear, 'IVX'), ['I', 'V', 'X'])

    def test_ai_answer_cannot_override_fixed_letters(self):
        user = User.objects.create_user('d', password='x', nickname='디')
        for order, (l, r) in enumerate([('P', 'I'), ('V', 'E'), ('X', 'O')], 1):
            SurveyAxis.objects.create(order=order, name=f'축{order}', left_letter=l, right_letter=r)
        for code in ['IVX', 'IVO']:
            SpendingType.objects.create(code=code, name=code)
        eat = Category.objects.create(code='eating_out', name='외식')
        food = Category.objects.create(code='groceries', name='생필품')
        Expense.objects.create(user=user, category=eat, title='x', amount=6000, spent_on='2026-11-03', is_planned=False)
        Expense.objects.create(user=user, category=food, title='y', amount=4000, spent_on='2026-11-04')
        self.client.force_authenticate(user)
        with mock.patch('surveys.services.call_ai', return_value={'code': 'IVO', 'reason': '이유'}):
            res = self.client.post('/api/v1/surveys/ledger-analysis/', {'start': '2026-11-01', 'end': '2026-11-30'})
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(res.json()['spending_type']['code'], 'IVX')   # 외식 60%·쇼핑 0% → 경험(X)
