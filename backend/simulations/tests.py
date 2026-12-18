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

    def test_saved_total_follows_server_rule(self):
        """'전체' 항목이 있으면 저장 목록의 총 절약액도 그 값 (카테고리 항목과 더하지 않음)"""
        body = {'start': '2026-11-01', 'end': '2026-11-30', 'title': '전체와 식비',
                'items': [{'category': None, 'target_amount': 250000},
                          {'category': self.food.id, 'target_amount': 240000}]}
        res = self.client.post('/api/v1/simulations/', body, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['period_saving'], 50000)
        self.assertEqual(res.data['result']['period_saving'], 50000)
        self.assertEqual(self.client.get('/api/v1/simulations/').data['results'][0]['period_saving'], 50000)

    def test_increase_is_negative_saving(self):
        body = {'start': '2026-11-01', 'end': '2026-11-30', 'title': '늘어남',
                'items': [{'category': self.food.id, 'target_amount': 330000}]}
        res = self.client.post('/api/v1/simulations/', body, format='json')
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['period_saving'], -30000)
        self.assertEqual(res.data['items'][0]['saving'], -30000)

    def test_saved_list_is_paginated(self):
        body = {'start': '2026-11-01', 'end': '2026-11-30',
                'items': [{'category': self.food.id, 'target_amount': 240000}]}
        for i in range(21):
            self.client.post('/api/v1/simulations/', {**body, 'title': f'시뮬 {i}'}, format='json')
        first = self.client.get('/api/v1/simulations/').data
        self.assertEqual((first['count'], len(first['results'])), (21, 20))
        second = self.client.get('/api/v1/simulations/?page=2').data
        self.assertEqual(len(second['results']), 1)
        self.assertIsNone(second['next'])

    def test_only_owner_can_read_or_delete(self):
        body = {'start': '2026-11-01', 'end': '2026-11-30', 'title': '내 것',
                'items': [{'category': self.food.id, 'target_amount': 240000}]}
        sim_id = self.client.post('/api/v1/simulations/', body, format='json').data['id']
        other = User.objects.create_user('other', password='x', nickname='남')
        self.client.force_authenticate(other)
        self.assertEqual(self.client.get('/api/v1/simulations/').data['count'], 0)
        self.assertEqual(self.client.get(f'/api/v1/simulations/{sim_id}/').status_code, 404)
        self.assertEqual(self.client.delete(f'/api/v1/simulations/{sim_id}/').status_code, 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/v1/simulations/').status_code, 401)
