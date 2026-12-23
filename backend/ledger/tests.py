from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APITestCase

from .models import Category, Expense

User = get_user_model()


class LedgerTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user('u', password='x', nickname='유')
        self.other = User.objects.create_user('o', password='x', nickname='오')
        self.food = Category.objects.create(code='food', name='식비')
        self.cafe = Category.objects.create(code='cafe', name='카페')
        self.client.force_authenticate(self.user)

    def test_period_filter_and_summary(self):
        for day, cat, amount in [('2026-11-01', self.food, 10000), ('2026-11-15', self.cafe, 5000),
                                 ('2026-12-01', self.food, 7000)]:
            res = self.client.post('/api/v1/expenses/', {
                'category': cat.id, 'title': '기록', 'amount': amount, 'spent_on': day,
            })
            self.assertEqual(res.status_code, 201, res.data)
        Expense.objects.create(user=self.other, category=self.food, title='남의 것', amount=1, spent_on='2026-11-02')

        res = self.client.get('/api/v1/expenses/?start=2026-11-01&end=2026-11-30')
        self.assertEqual(res.data['count'], 2)

        res = self.client.get('/api/v1/analysis/summary/?start=2026-11-01&end=2026-11-30')
        self.assertEqual(res.data['total'], 15000)
        self.assertEqual(res.data['by_category'][0]['name'], '식비')

    def test_page_size(self):
        Expense.objects.bulk_create([
            Expense(user=self.user, category=self.food, title=f'{i}', amount=1, spent_on='2026-11-02') for i in range(45)])
        url = '/api/v1/expenses/?start=2026-11-01&end=2026-11-30'
        first = self.client.get(url).data
        self.assertEqual((first['count'], len(first['results'])), (45, 20))
        # 두 쪽을 한 번에 받은 것과 한 쪽씩 받은 것이 같음
        both = self.client.get(url + '&page_size=40').data
        second = self.client.get(url + '&page=2').data
        self.assertEqual([e['id'] for e in both['results']], [e['id'] for e in first['results'] + second['results']])
        self.assertTrue(both['next'])

    def test_bad_period(self):
        res = self.client.get('/api/v1/expenses/?start=2026-12-01&end=2026-11-01')
        self.assertEqual(res.status_code, 400)

    def test_cannot_see_others_expense(self):
        e = Expense.objects.create(user=self.other, category=self.food, title='x', amount=1, spent_on='2026-11-02')
        self.assertEqual(self.client.get(f'/api/v1/expenses/{e.id}/').status_code, 404)


class SampleDataTests(APITestCase):
    """load_sample: 화면 확인용 샘플 데이터"""

    def test_load_twice_and_clear(self):
        from django.core.management import call_command
        from io import StringIO
        from prices.models import GoodPriceShop, Product
        from django.utils import timezone
        from stats.models import HouseholdSpending

        call_command('load_sample', stdout=StringIO())
        call_command('load_sample', stdout=StringIO())  # 다시 실행해도 겹치지 않음
        demo = get_user_model().objects.get(username='demo')
        self.assertTrue(demo.expenses.exists())
        # 자기 자신을 팔로우하는 샘플 사용자가 없음
        for user in get_user_model().objects.filter(username__startswith='sample_'):
            self.assertFalse(user.followings.filter(pk=user.pk).exists(), user.username)
        # 예시 가게는 만들지 않음
        self.assertFalse(GoodPriceShop.objects.exists())
        # 규칙 모임 3개: 기록값은 각자의 가계부로 계산, 기록은 시작일 ~ 오늘 안
        from challenges.logs import ledger_value
        from challenges.models import Challenge, ChallengeLog
        self.assertFalse(Challenge.objects.filter(category=None).exists())  # 카테고리는 필수
        rule_challenges = Challenge.objects.exclude(rule_type='')
        self.assertEqual(rule_challenges.count(), 3)
        for log in ChallengeLog.objects.select_related('challenge__category', 'user')[:20]:
            self.assertTrue(log.challenge.start_on <= log.date <= min(log.challenge.end_on, timezone.localdate()))
            self.assertEqual(log.value, ledger_value(log.challenge, log.user, log.date)['value'])
        # 직접 만든(목표) 모임도 목표와 기록이 있음
        manual = Challenge.objects.filter(rule_type='')
        self.assertTrue(all(c.has_calendar for c in manual))
        self.assertTrue(ChallengeLog.objects.filter(challenge__in=manual).exists())
        coffee = rule_challenges.get(title='3천 원 커피 탐험대')
        self.client.force_authenticate(demo)
        summary = self.client.get(f'/api/v1/challenges/{coffee.id}/logs/').data['summary']
        self.assertEqual(summary['total_days'], 14)
        self.assertGreater(summary['success_days'] + summary['failed_days'], 0)

        self.client.force_authenticate(demo)
        benchmark = self.client.get('/api/v1/analysis/benchmark/').data
        self.assertTrue(benchmark['available'])
        self.assertTrue(benchmark['groups'])
        inflation = self.client.get('/api/v1/analysis/inflation/').data
        self.assertTrue(inflation['available'])
        product = Product.objects.get(name='흰우유 1L')
        self.assertTrue(self.client.get(f'/api/v1/products/{product.id}/').data['prices'])

        real_user = get_user_model().objects.create_user(username='real', password='x-pass-1234')
        shop = {'sido': '경상북도', 'sigungu': '구미시', 'business_type': '한식', 'base_date': '2026-09-30'}
        GoodPriceShop.objects.create(name='든든 식당 (예시)', address='옛 예시', **shop)  # 예전 버전이 만든 가게
        GoodPriceShop.objects.create(name='진짜 식당', address='실제', **shop)
        call_command('load_sample', '--clear', stdout=StringIO())
        self.assertEqual(list(GoodPriceShop.objects.values_list('name', flat=True)), ['진짜 식당'])
        self.assertFalse(get_user_model().objects.filter(username='demo').exists())
        self.assertTrue(get_user_model().objects.filter(pk=real_user.pk).exists())
        self.assertFalse(Product.objects.exists())
        self.assertFalse(HouseholdSpending.objects.exists())

    def test_clear_data_keeps_sample_users_and_real_data(self):
        from django.core.management import call_command
        from io import StringIO
        from prices.models import GoodPriceShop, Product
        import datetime
        from stats.models import HouseholdSpending, PriceIndex

        call_command('load_sample', stdout=StringIO())
        real = Product.objects.create(source_id='1520', name='실제 상품',
                                      kind=Product.objects.first().kind)
        real_index = PriceIndex.objects.create(item_code='T', item_name='총지수', year_month=datetime.date(2026, 11, 1), value=100)
        out = StringIO()
        call_command('load_sample', '--clear-data', stdout=out)
        self.assertIn('상품', out.getvalue())
        self.assertTrue(get_user_model().objects.filter(username='demo').exists())
        self.assertEqual(list(Product.objects.values_list('pk', flat=True)), [real.pk])
        self.assertFalse(GoodPriceShop.objects.filter(name__endswith=' (예시)').exists())
        self.assertFalse(HouseholdSpending.objects.exists())
        self.assertEqual(list(PriceIndex.objects.values_list('pk', flat=True)), [real_index.pk])


class InputLimitTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('limit', password='x', nickname='한도')
        self.cat = Category.objects.create(code='food', name='식비')
        self.client.force_authenticate(self.user)

    def test_expense_limits(self):
        from datetime import timedelta
        from django.utils import timezone
        tomorrow = timezone.localdate() + timedelta(days=1)
        base = {'category': self.cat.id, 'title': 'x', 'amount': 1000, 'spent_on': str(timezone.localdate())}
        self.assertEqual(self.client.post('/api/v1/expenses/', base).status_code, 201)
        self.assertEqual(self.client.post('/api/v1/expenses/', {**base, 'spent_on': str(tomorrow)}).status_code, 201)
        self.assertEqual(self.client.post('/api/v1/expenses/', {**base, 'amount': 100_000_001}).status_code, 400)

    def test_challenge_limits(self):
        body = {'title': 'x', 'what': 'x', 'category': self.cat.id, 'start_on': '2027-01-01', 'end_on': '2027-01-31'}
        self.assertEqual(self.client.post('/api/v1/challenges/', {**body, 'max_members': 501}).status_code, 400)
        self.assertEqual(self.client.post('/api/v1/challenges/', {**body, 'target_amount': 100_000_001}).status_code, 400)
        self.assertEqual(self.client.post('/api/v1/challenges/', {**body, 'end_on': '2028-01-02'}).status_code, 400)  # 367일
        self.assertEqual(self.client.post('/api/v1/challenges/', {**body, 'target_amount': 30000}).status_code, 201)


class UpcomingExpenseTests(APITestCase):
    """미래 지출: 저장은 되지만 그 날짜가 되기 전에는 어떤 합계에도 들어가지 않음"""

    def setUp(self):
        from datetime import timedelta
        from django.utils import timezone
        self.user = get_user_model().objects.create_user('up', password='x', nickname='예정')
        self.cat = Category.objects.create(code='cafe', name='카페·간식')
        self.client.force_authenticate(self.user)
        self.today = timezone.localdate()
        self.start, self.later = self.today - timedelta(days=9), self.today + timedelta(days=5)
        for day, amount in ((self.today, 5000), (self.later, 70000)):
            res = self.client.post('/api/v1/expenses/', {'category': self.cat.id, 'title': 'x', 'amount': amount, 'spent_on': str(day)})
            self.assertEqual(res.status_code, 201, res.data)
        self.period = {'start': str(self.start), 'end': str(self.later)}

    def test_summary_counts_until_today_and_list_shows_all(self):
        self.assertEqual(self.client.get('/api/v1/expenses/', self.period).data['count'], 2)
        data = self.client.get('/api/v1/analysis/summary/', self.period).data
        self.assertEqual((data['total'], data['count'], data['days']), (5000, 1, 10))
        self.assertEqual([d['date'] for d in data['daily']], [str(self.today)])
        self.assertEqual(data['upcoming'], {'count': 1, 'amount': 70000, 'last_date': str(self.later)})

    def test_period_entirely_in_future(self):
        data = self.client.get('/api/v1/analysis/summary/', {'start': str(self.later), 'end': str(self.later)}).data
        self.assertEqual((data['total'], data['days']), (0, 1))

    def test_counted_when_the_day_comes(self):
        from unittest import mock
        with mock.patch('django.utils.timezone.localdate', return_value=self.later):
            data = self.client.get('/api/v1/analysis/summary/', self.period).data
        self.assertEqual((data['total'], data['days'], data['upcoming']['count']), (75000, 15, 0))

    def test_patterns_and_simulation(self):
        from .patterns import analyze
        result = analyze(self.user, self.start, self.later)
        self.assertEqual((result['total'], result['days']), (5000, 10))
        res = self.client.post('/api/v1/challenges/rule-preview/', {'category': self.cat.id, **self.period}, format='json')
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual((res.data['baseline']['base_cost'], res.data['days']), (5000, 10))


class EducationCategoryMigrationTests(TestCase):
    """교육 카테고리 추가 마이그레이션 (12/23)"""

    def run_migration(self):
        import importlib

        from django.apps import apps
        importlib.import_module('ledger.migrations.0004_education_category').forwards(apps, None)

    def test_added_to_existing_db_same_as_fixture(self):
        from django.core.management import call_command
        rows = lambda: list(Category.objects.values_list('pk', 'code', 'name', 'order', 'color'))
        call_command('loaddata', 'categories', verbosity=0)
        fixture = rows()
        self.assertEqual([r[2] for r in fixture][-4:], ['의료·병원', '교육', '문화·여가', '기타'])
        Category.objects.filter(code='education').delete()   # 13종이던 때로
        Category.objects.filter(code='culture').update(order=12)
        Category.objects.filter(code='etc').update(order=13)
        self.run_migration()
        self.run_migration()                                 # 다시 돌려도 늘어나지 않음
        self.assertEqual(rows(), fixture)

    def test_empty_db_is_left_for_loaddata(self):
        self.run_migration()
        self.assertFalse(Category.objects.exists())


class ThirteenCategoriesMigrationTests(TestCase):
    """카테고리 10종 → 13종 마이그레이션 (12/22): 기존 DB 에는 새 카테고리를 넣고 이름·순서를 고침"""

    def run_migration(self):
        import importlib

        from django.apps import apps
        importlib.import_module('ledger.migrations.0003_thirteen_categories').forwards(apps, None)

    def test_existing_categories_are_updated_and_new_ones_added(self):
        old = ['groceries', 'eating_out', 'delivery', 'cafe', 'transport', 'telecom', 'subscription', 'shopping',
               'culture', 'etc']
        for pk, code in enumerate(old, start=1):
            Category.objects.create(pk=pk, code=code, name='구독' if code == 'subscription' else code, order=pk)
        self.run_migration()
        self.assertEqual(list(Category.objects.values_list('name', flat=True)), [
            '생필품', '식료품', '외식', '배달', '카페·간식', '교통', '주거·공과금', '통신', '보험·구독', '쇼핑·미용',
            '의료·병원', '문화·여가', '기타'])
        self.assertEqual(Category.objects.get(code='food').pk, 11)          # fixture 와 같은 pk
        self.assertEqual(Category.objects.get(code='subscription').pk, 7)   # 기존 기록이 가리키는 pk 는 그대로
        self.run_migration()                                                # 다시 돌려도 늘어나지 않음
        self.assertEqual(Category.objects.count(), 13)

    def test_empty_db_is_left_for_loaddata(self):
        self.run_migration()
        self.assertFalse(Category.objects.exists())
