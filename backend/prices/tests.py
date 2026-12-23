import tempfile
from datetime import date
from pathlib import Path
from unittest import mock

from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APITestCase

from .models import GoodPriceShop, Kind, PriceSummary, Product, ShopMenu
from .services import alternatives, guess_store_type, normalize_volume, parse_menu_price


class ServiceTests(TestCase):
    def test_store_type_guess_order(self):
        self.assertEqual(guess_store_type('이마트24 구미점'), 'convenience')
        self.assertEqual(guess_store_type('이마트 구미점'), 'mart')
        self.assertEqual(guess_store_type('롯데슈퍼 원평점'), 'ssm')
        self.assertEqual(guess_store_type('구미새마을중앙시장'), 'market')
        self.assertEqual(guess_store_type('아무 가게', 'CS'), 'convenience')
        self.assertIsNone(guess_store_type('아무 가게'))

    def test_volume_and_menu_price(self):
        self.assertEqual(normalize_volume('1.5', 'L'), (1500.0, 'ml'))
        self.assertEqual(normalize_volume('500', 'g'), (500.0, 'g'))
        self.assertEqual(normalize_volume('', 'g'), (None, ''))
        self.assertEqual(parse_menu_price('6,000~8,000'), 6000)
        self.assertEqual(parse_menu_price('7000원'), 7000)
        self.assertIsNone(parse_menu_price('시가'))

    def test_alternatives(self):
        kind = Kind.objects.create(code='W', name='생수')
        day = date(2026, 12, 11)
        base = Product.objects.create(source_id='1', name='생수A 2L', kind=kind, volume=2000, unit='ml')
        cheap = Product.objects.create(source_id='2', name='생수B 2L', kind=kind, volume=2000, unit='ml')
        huge = Product.objects.create(source_id='3', name='생수C 10L', kind=kind, volume=10000, unit='ml')
        for product, price in [(base, 1000), (cheap, 800), (huge, 3000)]:
            PriceSummary.objects.create(product=product, store_type='mart', surveyed_on=day, min_price=price,
                                        median_price=price, max_price=price, store_count=1)
        _, info, found = alternatives(base)
        self.assertEqual(info['unit_price'], 50.0)
        self.assertEqual([f['product'] for f in found], [cheap])  # 10L 은 용량 2배 초과라 제외


STORE_XML = """<response><header><resultCode>00</resultCode></header><body><items>
<item><entpId>1</entpId><entpName>이마트 구미점</entpName><entpTypeCode>LM</entpTypeCode></item>
<item><entpId>2</entpId><entpName>GS25 원평점</entpName></item>
</items></body></response>"""
PRODUCT_XML = """<response><body><items>
<item><goodId>100</goodId><goodName>생수 2L</goodName><goodSmlclsCode>W01</goodSmlclsCode>
<goodTotalCnt>2</goodTotalCnt><goodTotalDivCode>L</goodTotalDivCode></item>
</items></body></response>"""
STANDARD_XML = """<response><body><items><item><code>W01</code><codeName>생수</codeName></item></items></body></response>"""
PRICE_XML = """<response><body><items>
<item><entpId>1</entpId><goodId>100</goodId><goodPrice>900</goodPrice><goodDcYn>Y</goodDcYn></item>
<item><entpId>2</entpId><goodId>100</goodId><goodPrice>1500</goodPrice></item>
</items></body></response>"""


def fake_get(url, params=None):
    body = {'getStoreInfoSvc': STORE_XML, 'getProductInfoSvc': PRODUCT_XML,
            'getStandardInfoSvc': STANDARD_XML, 'getProductPriceInfoSvc': PRICE_XML}[url.rsplit('/', 1)[1]]
    return mock.Mock(status_code=200, text=body)


@override_settings(DATA_GO_KR_KEY='test-key')
class FetchPricesTests(TestCase):
    def test_fetch_prices(self):
        with mock.patch('prices.client.get', side_effect=fake_get):
            call_command('fetch_prices', '--dates', '20261211', stdout=mock.Mock())
        product = Product.objects.get(source_id='100')
        self.assertEqual((product.kind.name, product.volume, product.unit), ('생수', 2000.0, 'ml'))
        mart = PriceSummary.objects.get(product=product, store_type='mart')
        self.assertEqual((mart.median_price, mart.sale_min_price), (900, 900))
        self.assertTrue(PriceSummary.objects.filter(product=product, store_type='convenience').exists())

    def test_api_error_message(self):
        error = ('<OpenAPI_ServiceResponse><cmmMsgHeader><returnAuthMsg>SERVICE_KEY_IS_NOT_REGISTERED_ERROR'
                 '</returnAuthMsg><returnReasonCode>30</returnReasonCode></cmmMsgHeader></OpenAPI_ServiceResponse>')
        with mock.patch('prices.client.get', return_value=mock.Mock(status_code=200, text=error)):
            with self.assertRaisesMessage(Exception, 'SERVICE_KEY_IS_NOT_REGISTERED_ERROR'):
                call_command('fetch_prices', '--dates', '20261211', stdout=mock.Mock())


class ImportShopsTests(APITestCase):
    def test_import_and_filter(self):
        csv_text = ('시도,시군,업종,업소명,주소,메뉴1,가격1,메뉴2,가격2,메뉴3,가격3,메뉴4,가격4\n'
                    '경상북도,구미시,한식,착한식당,구미시 1번지,김치찌개,"7,000",제육,"8,000~9,000",,,,\n'
                    '대구광역시,중구,이미용업,착한미용실,중구 2번지,커트,시가,,,,,,\n')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'shops.csv'
            path.write_text(csv_text, encoding='cp949')
            call_command('import_shops', str(path), '--base-date', '2026-09-30', stdout=mock.Mock())
            call_command('import_shops', str(path), stdout=mock.Mock())  # 다시 넣어도 중복 없음
        self.assertEqual(GoodPriceShop.objects.count(), 2)
        shop = GoodPriceShop.objects.get(name='착한식당')
        self.assertEqual([m.price for m in shop.menus.all()], [7000, 8000])

        res = self.client.get('/api/v1/shops/?sido=경상북도,대구광역시&max_price=7500')
        self.assertEqual(res.data['count'], 1)
        res = self.client.get('/api/v1/shops/?restaurant=true')
        self.assertEqual(res.data['results'][0]['name'], '착한식당')
        self.assertIn('경상북도', self.client.get('/api/v1/shops/filters/').data['sido'])


class BusinessGroupTests(APITestCase):
    def setUp(self):
        for i, business in enumerate(['이용업', '미용업', '세탁업', '기타요식업', '일식', '양식', '한식', '새 업종']):
            GoodPriceShop.objects.create(name=f'가게{i}', sido='경상북도', sigungu='구미시', business_type=business,
                                         address=f'{i}번지', base_date=date(2026, 9, 30))

    def names(self, **params):
        rows = self.client.get('/api/v1/shops/', params).data['results']
        return sorted(row['business_type'] for row in rows)

    def test_options_are_grouped(self):
        options = self.client.get('/api/v1/shops/filters/').data['business_type']
        self.assertEqual(options, ['한식', '일식·양식', '카페·빵집·기타 음식', '이·미용', '세탁', '새 업종'])

    def test_filter_by_group_or_original(self):
        self.assertEqual(self.names(business_type='이·미용'), ['미용업', '이용업'])
        self.assertEqual(self.names(business_type='일식·양식'), ['양식', '일식'])
        self.assertEqual(self.names(business_type='이용업'), ['이용업'])   # 원본 업종도 그대로 됨
        self.assertEqual(self.names(business_type='새 업종'), ['새 업종'])
        self.assertEqual(self.names(restaurant='true'), ['양식', '일식', '한식'])   # 카페·빵집은 식당이 아님

    def test_group_in_response(self):
        row = self.client.get('/api/v1/shops/', {'business_type': '세탁'}).data['results'][0]
        self.assertEqual((row['business_type'], row['business_group']), ('세탁업', '세탁'))


EMPTY_PRICE_XML = '<response><result/><resultCode>00</resultCode><resultMsg>ok</resultMsg></response>'


@override_settings(DATA_GO_KR_KEY='test-key')
class FetchPricesSkipEmptyDayTests(TestCase):
    def test_skips_day_without_prices(self):
        calls = []

        def get_by_day(url, params=None):
            if url.endswith('getProductPriceInfoSvc'):
                calls.append(params['goodInspectDay'])
                body = PRICE_XML if params['goodInspectDay'] == '20261204' else EMPTY_PRICE_XML
                return mock.Mock(status_code=200, text=body)
            return fake_get(url, params)

        with mock.patch('prices.client.get', side_effect=get_by_day):
            call_command('fetch_prices', '--dates', '20261211,20261204', stdout=mock.Mock())
        days = set(PriceSummary.objects.values_list('surveyed_on', flat=True))
        self.assertEqual([d.isoformat() for d in days], ['2026-12-04'])
        self.assertEqual(calls.count('20261211'), 1)  # 가격 없는 날은 확인 1번만


class SavingTipsTests(APITestCase):
    """시뮬레이션의 실제 절약 방법"""
    url = '/api/v1/saving-tips/'
    region = {'sido': '경상북도', 'sigungu': '구미시'}

    def shop(self, name, menu, price, business_type='기타요식업', sigungu='구미시', side=None):
        shop = GoodPriceShop.objects.create(name=name, sido='경상북도', sigungu=sigungu, business_type=business_type,
                                            address=name, base_date=date(2026, 9, 30))
        ShopMenu.objects.create(shop=shop, order=1, name=menu, price=price)
        if side:
            ShopMenu.objects.create(shop=shop, order=2, name=side[0], price=side[1])

    def product(self, name, kind, volume, prices, unit='ea', day=date(2026, 12, 4), stores=10):
        kind, _ = Kind.objects.get_or_create(code=kind, defaults={'name': kind.replace('SAMPLE-', '')})
        product = Product.objects.create(source_id=name, name=name, kind=kind, volume=volume, unit=unit)
        for store_type, price in prices.items():
            PriceSummary.objects.create(product=product, store_type=store_type, surveyed_on=day, min_price=price,
                                        median_price=price, max_price=price, store_count=stores)
        return product

    def get(self, category, price=3000, **params):
        return self.client.get(self.url, {'category': category, 'my_price': price, **params})

    def test_shops_under_price_in_region(self):
        self.shop('가', '아메리카노', 2000)
        self.shop('나', '아메리카노(HOT)', 2500)
        self.shop('다', '소금빵', 3000)
        self.shop('라', '라떼', 3500, side=('쿠키', 1000))  # 대표 메뉴가 비싸면 뺌
        self.shop('마', '아메리카노', 1000, sigungu='포항시')
        self.shop('바', '김밥', 2500, business_type='한식')
        self.shop('사', '학생 음료', 1000)
        shops = self.get('cafe', **self.region).data['shops']
        self.assertEqual([i['name'] for i in shops['items']], ['가', '나', '다'])
        self.assertEqual((shops['total'], shops['count'], shops['base_date']), (4, 3, date(2026, 9, 30)))
        self.assertEqual([i['name'] for i in self.get('eating_out', **self.region).data['shops']['items']], ['바'])

    def test_different_menus_first(self):
        for i in range(7):
            self.shop(f'커피{i}', '아메리카노', 1000 + i)
        self.shop('빵', '소금빵', 2900)
        shops = self.get('cafe', **self.region).data['shops']
        self.assertEqual(shops['count'], 8)
        self.assertEqual(len(shops['items']), 6)
        self.assertEqual(shops['items'][-1]['name'], '빵')

    def test_region_and_input(self):
        self.shop('가', '아메리카노', 2000)
        shops = self.get('cafe').data['shops']
        self.assertTrue(shops['need_region'])
        self.assertEqual(shops['items'], [])
        self.assertEqual(self.get('cafe', sido='경상북도').status_code, 400)
        self.assertEqual(self.get('cafe', sido='경상북도', sigungu='없는시').status_code, 400)
        self.assertEqual(self.get('cafe', price=0).status_code, 400)
        self.assertEqual(self.get('transport').data, {'shops': None, 'products': None})

    def test_cheapest_unit_price(self):
        cheap = self.product('라면A', '라면', 5, {'mart': 3000, 'convenience': 4000})
        self.product('라면B', '라면', 4, {'mart': 3200})
        self.product('라면C', '라면', 1, {'mart': 1000})
        self.product('라면D', '라면', 5, {'mart': 500}, stores=1)  # 한 매장에서만 본 가격
        self.product('라면E', '라면', 5, {'mart': 400}, day=date(2026, 11, 20))  # 지난 조사
        self.product('라면F', 'SAMPLE-라면', 5, {'mart': 300}, day=date(2026, 12, 20))  # 예시 데이터
        self.product('우유A', '우유', 1000, {'mart': 3000}, unit='ml')  # 견줄 상품이 없음
        products = self.get('food').data['products']
        self.assertEqual((products['surveyed_on'], products['purpose'], len(products['items'])), (date(2026, 12, 4), 'same', 1))
        item = products['items'][0]
        self.assertEqual((item['product_id'], item['price'], item['unit_price'], item['typical_unit_price'], item['diff_rate']),
                         (cheap.id, 3000, 600.0, 800.0, 0.25))
        self.assertEqual(self.get('delivery').data['products']['purpose'], 'home')

    def test_no_price_data(self):
        self.assertEqual(self.get('food').data['products']['items'], [])
