from datetime import date
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import override_settings
from rest_framework.test import APITestCase

from ledger.models import Category, Expense

from .models import HouseholdSpending, PriceIndex

User = get_user_model()


class AnalysisTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user('u', password='x', nickname='유', household_size=1)
        self.client.force_authenticate(self.user)
        eat = Category.objects.create(code='eating_out', name='외식')
        bus = Category.objects.create(code='transport', name='교통')
        etc = Category.objects.create(code='etc', name='기타')
        for cat, amount in [(eat, 300000), (bus, 100000), (etc, 50000)]:
            Expense.objects.create(user=self.user, category=cat, title='x', amount=amount, spent_on='2026-11-10')

    def test_benchmark(self):
        HouseholdSpending.objects.create(year=2025, household_size=1, item_code='A', item_name='음식·숙박',
                                         monthly_amount=250000, source='KOSIS')
        res = self.client.get('/api/v1/analysis/benchmark/?start=2026-11-01&end=2026-11-30')
        food = next(g for g in res.data['groups'] if g['key'] == 'food_out')
        self.assertEqual((food['my_monthly'], food['average']), (300000, 250000))
        self.assertEqual(food['diff_rate'], 0.2)
        self.assertEqual(res.data['excluded_categories'], ['기타'])

    def test_inflation(self):
        for name, ago, now in [('총지수', 100, 102), ('음식 및 숙박', 100, 105), ('교통', 100, 101)]:
            PriceIndex.objects.create(item_code=name, item_name=name, year_month=date(2025, 11, 1), value=ago)
            PriceIndex.objects.create(item_code=name, item_name=name, year_month=date(2026, 11, 1), value=now)
        res = self.client.get('/api/v1/analysis/inflation/?start=2026-11-01&end=2026-11-30')
        self.assertEqual(res.data['base_month'], '2026-11')
        self.assertEqual(res.data['overall_rate'], 0.02)
        self.assertEqual(res.data['my_rate'], 0.04)  # 외식 75% × 5% + 교통 25% × 1%

    def test_no_data(self):
        self.assertFalse(self.client.get('/api/v1/analysis/benchmark/').data['available'])
        self.assertFalse(self.client.get('/api/v1/analysis/inflation/').data['available'])


@override_settings(ECOS_API_KEY='k', KOSIS_API_KEY='k')
class FetchStatsTests(APITestCase):
    def test_fetch_price_index(self):
        payload = {'StatisticSearch': {'list_total_count': 2, 'row': [
            {'ITEM_CODE1': '0', 'ITEM_NAME1': '총지수', 'TIME': '202611', 'DATA_VALUE': '117.5'},
            {'ITEM_CODE1': 'A11', 'ITEM_NAME1': '음식 및 숙박', 'TIME': '202611', 'DATA_VALUE': '121.02'},
        ]}}
        with mock.patch('stats.management.commands.fetch_price_index.get',
                        return_value=mock.Mock(json=lambda: payload)):
            call_command('fetch_price_index', stdout=mock.Mock())
            call_command('fetch_price_index', stdout=mock.Mock())  # 다시 받아도 중복 없음
        self.assertEqual(PriceIndex.objects.count(), 2)

    def test_fetch_household(self):
        rows = [
            {'C1': '01', 'C1_NM': '1인', 'C2': 'F', 'C2_NM': '음식·숙박', 'ITM_ID': 'T1', 'ITM_NM': '금액',
             'UNIT_NM': '원', 'PRD_DE': '2025', 'DT': '301,234'},
            {'C1': '02', 'C1_NM': '2인', 'C2': 'T', 'C2_NM': '교통', 'ITM_ID': 'T1', 'ITM_NM': '금액',
             'UNIT_NM': '천원', 'PRD_DE': '2025', 'DT': '250.5'},
            {'C1': '04', 'C1_NM': '4인', 'C2': 'T', 'C2_NM': '교통', 'ITM_ID': 'T1', 'ITM_NM': '금액',
             'UNIT_NM': '원', 'PRD_DE': '2025', 'DT': '1'},
        ]
        with mock.patch('stats.management.commands.fetch_household.get',
                        return_value=mock.Mock(json=lambda: rows)):
            call_command('fetch_household', stdout=mock.Mock())
        self.assertEqual(HouseholdSpending.objects.count(), 2)
        self.assertEqual(HouseholdSpending.objects.get(household_size=2).monthly_amount, 250500)

    def test_fetch_household_numbered_items_and_worker_split(self):
        """실제 통계표(DT_1L9U105) 모양: 항목 앞 번호, 개편 뒤 이름, 가구 구분 3종"""
        def row(size, code, name, itm, amount):
            return {'C1': size, 'C1_NM': size, 'C2': code, 'C2_NM': name, 'ITM_ID': itm, 'ITM_NM': itm,
                    'UNIT_NM': '원', 'PRD_DE': '2025', 'DT': amount}
        rows = [
            row('1인', 'F', '11.음식 · 숙박', '전체가구', '312736.148'),
            row('1인', 'F', '11.음식 · 숙박', '근로자가구', '378333.725'),
            row('1인', 'F', '11.음식 · 숙박', '근로자외가구', '213262.146'),
            row('1인', 'T', '07.교통 · 운송', '전체가구', '200000'),
            row('1인', 'C', '08.정보통신', '전체가구', '50000'),
        ]
        with mock.patch('stats.management.commands.fetch_household.get',
                        return_value=mock.Mock(json=lambda: rows)):
            call_command('fetch_household', stdout=mock.Mock())
        self.assertEqual(HouseholdSpending.objects.count(), 3)
        self.assertEqual(HouseholdSpending.objects.get(item_code='F').monthly_amount, 312736)
