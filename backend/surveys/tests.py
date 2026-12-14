from unittest import mock

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from common.ai import AIUnavailable
from ledger.models import Category, Expense

from .models import SpendingType, SurveyAxis, SurveyQuestion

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
