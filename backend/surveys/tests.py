from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APITestCase

from common.ai import AIUnavailable
from ledger.models import Category, Expense

from .models import SpendingType, SurveyAxis, SurveyQuestion, SurveyResult
from .services import score_answers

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
