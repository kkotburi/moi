from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from ledger.models import Category, Expense

User = get_user_model()


class SimulationTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user('u', password='x', nickname='유')
        self.client.force_authenticate(self.user)
        self.food = Category.objects.create(code='food', name='식비')
        Expense.objects.create(user=self.user, category=self.food, title='x', amount=300000, spent_on='2026-11-10')

    def test_preview_and_save(self):
        body = {'start': '2026-11-01', 'end': '2026-11-30',
                'items': [{'category': self.food.id, 'target_amount': 240000}]}
        res = self.client.post('/api/v1/simulations/preview/', body, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['period_saving'], 60000)
        self.assertEqual(res.data['monthly_saving'], 60000)
        self.assertEqual(res.data['yearly_saving'], 730000)

        res = self.client.post('/api/v1/simulations/', {**body, 'title': '식비 줄이기'}, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['items'][0]['saving'], 60000)
        self.assertEqual(self.client.get('/api/v1/simulations/').data['count'], 1)
