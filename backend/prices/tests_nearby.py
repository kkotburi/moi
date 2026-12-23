import logging
import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APITestCase

from common.logs import MaskPrivateParams
from common.throttles import NearbyThrottle

from .geo import bounding_box, distance_km, valid_point
from .models import GoodPriceShop, Kind, PriceSummary, Product, ShopMenu, Store, StoreProductPrice
from .nearby import menu_matcher, normalize_menu
from .regions import store_region

GUMI = {'sido': '경상북도', 'sigungu': '구미시'}


class MenuMatchTests(SimpleTestCase):
    def match(self, query, menu):
        return menu_matcher(query)(normalize_menu(menu))

    def test_same_menu_only(self):
        self.assertTrue(self.match('김치찌개', '돼지 김치찌게'))
        self.assertFalse(self.match('김치찌개', '된장찌개'))

    def test_synonyms(self):
        for query, menu in [('컷', '성인 커트'), ('커트', '남성컷트'), ('자장면', '짜장면'), ('돈카츠', '돈가스'), ('파마', '일반펌')]:
            self.assertTrue(self.match(query, menu), (query, menu))

    def test_limited_menus(self):
        self.assertFalse(self.match('커트', '학생커트'))
        self.assertFalse(self.match('목욕', '목욕료(미취학)'))
        self.assertTrue(self.match('목욕', '목욕 대인(초등학교 4학년 이상)'))
        self.assertTrue(self.match('고등어', '고등어구이'))
        self.assertTrue(self.match('학생 커트', '커트(학생)'))
        self.assertFalse(self.match('학생 커트', '성인커트'))


class StoreRegionTests(SimpleTestCase):
    def test_names_follow_good_price_shops(self):
        self.assertEqual(store_region('020900000', '경기 수원시 팔달구'), ('경기도', '수원시'))
        for code in ('020200000', '021200000', '021800000'):
            self.assertEqual(store_region(code, '광주 북구 용봉동')[0], '전남광주통합특별시')
        self.assertEqual(store_region('021700000', '세종특별자치시 한누리대로'), ('세종특별자치시', '세종특별자치시'))
        self.assertEqual(store_region('020700000', '인천 중구 운서동 1'), ('인천광역시', '영종구'))
        self.assertEqual(store_region('', ''), ('', ''))


class GeoTests(SimpleTestCase):
    def test_valid_point(self):
        here = (Decimal('36.119500'), Decimal('128.344000'))
        self.assertEqual(valid_point('36.1195', '128.344'), here)
        self.assertEqual(valid_point('128.344', '36.1195'), here)  # 위·경도가 바뀐 값
        for bad in [('1', '1'), ('', ''), (None, None), ('nan', '128'), ('41', '128')]:
            self.assertEqual(valid_point(*bad), (None, None), bad)

    def test_distance_and_box(self):
        self.assertAlmostEqual(distance_km(37.5665, 126.978, 35.1796, 129.0756), 325, delta=2)  # 서울-부산
        for lat in (33.2, 38.4):
            south, north, west, east = bounding_box(lat, 128, 20)
            for point in [(south, 128), (north, 128), (lat, west), (lat, east), (north, east)]:
                self.assertGreaterEqual(distance_km(lat, 128, *point), 20)


class LogMaskTests(SimpleTestCase):
    def test_private_params_are_masked(self):
        line = 'GET /api/v1/nearby/product-offers/?lat=36.1&product=5&my_price=3500&lng=128.3 HTTP/1.1'
        record = logging.LogRecord('django.server', logging.INFO, '', 0, '"%s" %s %s', (line, '200', '12'), None)
        MaskPrivateParams().filter(record)
        text = record.getMessage()
        for secret in ('36.1', '128.3', '3500'):
            self.assertNotIn(secret, text)
        self.assertIn('product=5', text)


class NearbyApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        kind = Kind.objects.create(code='W', name='생수')
        self.product = Product.objects.create(source_id='1', name='생수 2L', kind=kind)
        self.day = date(2026, 12, 11)
        self.stores = {}
        for key, price, extra in [('싼곳', 900, {}), ('보통', 1000, {}), ('비싼곳', 1500, {}),
                                  ('본사', 100, {'is_physical': False}), ('서울', 200, {'sido': '서울특별시', 'sigungu': '중구'})]:
            store = Store.objects.create(**{'source_id': key, 'name': key, 'store_type': 'mart', **GUMI, **extra})
            self.stores[key] = store
            StoreProductPrice.objects.create(store=store, product=self.product, surveyed_on=self.day, price=price)
        StoreProductPrice.objects.create(store=self.stores['비싼곳'], product=self.product,
                                         surveyed_on=date(2026, 11, 27), price=500)  # 옛 조사일
        self.add_shop('한식집A', '한식', [('김치찌개', 8000), ('된장찌개', 5000), ('김치 찌게', 7000)])
        self.add_shop('한식집B', '한식', [('돼지김치찌개', 9000)])
        self.add_shop('오류집', '한식', [('김치찌개', 6)])
        self.add_shop('미용실', '미용업', [('학생커트', 6000), ('성인 컷', 9000)])
        self.add_shop('서울미용실', '미용업', [('커트', 1000)], sido='서울특별시', sigungu='중구')

    def add_shop(self, name, business, menus, **region):
        shop = GoodPriceShop.objects.create(name=name, business_type=business, address=name,
                                            base_date=date(2026, 9, 30), **{**GUMI, **region})
        for i, (menu, price) in enumerate(menus):
            ShopMenu.objects.create(shop=shop, name=menu, price=price, order=i)

    def offers(self, **params):
        return self.client.get('/api/v1/nearby/product-offers/', {'product': self.product.id, **GUMI, **params})

    def shops(self, **params):
        return self.client.get('/api/v1/nearby/good-price-shops/', {'business_type': '한식', 'q': '김치찌개', **GUMI, **params})

    def test_product_offers_without_login(self):
        res = self.offers()
        self.assertEqual(res.status_code, 200)
        self.assertEqual([r['name'] for r in res.data['results']], ['싼곳', '보통', '비싼곳'])
        self.assertEqual(res.data['surveyed_on'], self.day)
        self.assertIsNone(res.data['results'][0]['saving'])
        self.assertIn('가장 싸요', res.data['results'][0]['reason'])
        self.assertIn('600원 비싸요', res.data['results'][2]['reason'])

    def test_my_price_keeps_cheaper_only(self):
        res = self.offers(my_price=1000)
        self.assertEqual([(r['name'], r['saving']) for r in res.data['results']], [('싼곳', 100)])
        self.assertEqual((res.data['count'], res.data['excluded_by_price']), (1, 2))
        self.assertEqual(self.offers(my_price=900).data['count'], 0)

    def test_limit_keeps_total_count(self):
        res = self.offers(limit=1)
        self.assertEqual((res.data['count'], len(res.data['results'])), (3, 1))

    def test_shops_pick_cheapest_matching_menu(self):
        res = self.shops()
        self.assertEqual([(r['name'], r['menu_name'], r['price']) for r in res.data['results']],
                         [('한식집A', '김치 찌게', 7000), ('한식집B', '돼지김치찌개', 9000)])
        res = self.shops(business_type='이·미용', q='컷')
        self.assertEqual([r['menu_name'] for r in res.data['results']], ['성인 컷'])
        self.assertEqual(self.shops(q='초밥').data['results'], [])

    def test_menu_options_match_search(self):
        params = {'business_type': '한식', **GUMI}
        options = self.client.get('/api/v1/nearby/menu-options/', params).data
        self.assertEqual(options[0], {'name': '김치찌개', 'shop_count': 2})
        for option in options:
            self.assertEqual(self.shops(q=option['name']).data['count'], option['shop_count'])
        hair = self.client.get('/api/v1/nearby/menu-options/', {**params, 'business_type': '이·미용'}).data
        self.assertEqual([o['name'] for o in hair], ['성인커트'])

    def test_bad_requests(self):
        for params in [{'sigungu': ''}, {'sido': '서울특별시'}, {'my_price': 0}, {'my_price': 'abc'}, {'limit': 31},
                       {'mode': 'nearest'}, {'lat': 36.1, 'lng': 128.3}]:  # 지역과 위치를 함께 보냄
            self.assertEqual(self.offers(**params).status_code, 400, params)
        self.assertEqual(self.offers(product=99999).status_code, 404)
        self.assertEqual(self.shops(q=' ').status_code, 400)
        self.assertEqual(self.shops(business_type='없는업종').status_code, 400)

    def test_throttled(self):
        with mock.patch.object(NearbyThrottle, 'get_rate', return_value='2/min'):
            codes = [self.offers().status_code for _ in range(3)]
        self.assertEqual(codes, [200, 200, 429])


class LocationApiTests(APITestCase):
    """내 위치 36.100, 128.300. 위도 0.01도는 약 1.11km"""
    HERE = {'lat': '36.100', 'lng': '128.300'}

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.product = Product.objects.create(source_id='1', name='생수', kind=Kind.objects.create(code='W', name='생수'))
        for name, lat, price in [('가까운곳', '36.110', 1200), ('먼최저가', '36.170', 1000), ('반경밖', '36.200', 100),
                                 ('좌표없음', None, 500)]:
            store = Store.objects.create(source_id=name, name=name, store_type='mart', **GUMI,
                                         latitude=lat, longitude=lat and '128.300')
            StoreProductPrice.objects.create(store=store, product=self.product, surveyed_on=date(2026, 12, 11), price=price)
        for name, lat in [('식당', '36.110'), ('먼식당', '36.140'), ('좌표없는식당', None)]:
            shop = GoodPriceShop.objects.create(name=name, address=name, business_type='한식', base_date=date(2026, 9, 30),
                                                **GUMI, latitude=lat, longitude=lat and '128.300')
            ShopMenu.objects.create(shop=shop, name='김치찌개', price=7000, order=1)

    def get(self, path='product-offers', **params):
        target = {'product': self.product.id} if path == 'product-offers' else {'business_type': '한식', 'q': '김치찌개'}
        return self.client.get(f'/api/v1/nearby/{path}/', {**target, **self.HERE, **params})

    def names(self, **params):
        return [row['name'] for row in self.get(**params).data['results']]

    def test_modes(self):
        self.assertEqual(self.names(mode='cheapest'), ['먼최저가', '가까운곳'])
        self.assertEqual(self.names(mode='nearest'), ['가까운곳', '먼최저가'])
        # 먼최저가 = 0.6 + 0.4×(1-7.78/10) = 0.689, 가까운곳 = 0.6×0.6 + 0.4×(1-1.11/10) = 0.716
        res = self.get()
        self.assertEqual(res.data['query']['mode'], 'balanced')
        self.assertEqual([(r['name'], r['score']) for r in res.data['results']], [('가까운곳', 0.716), ('먼최저가', 0.689)])
        self.assertEqual(res.data['results'][0]['reason'], '최저가보다 200원 비싸지만 6.7km 더 가까워요.')
        self.assertEqual(res.data['results'][0]['distance_km'], 1.1)
        self.assertEqual(res.data['excluded_no_location'], 1)

    def test_radius(self):
        self.assertEqual(self.names(radius_km=3), ['가까운곳'])
        self.assertIn('반경밖', self.names(radius_km=20))
        self.assertEqual(self.get(radius_km=7).status_code, 400)

    def test_shops_default_radius_is_3km(self):
        res = self.get('good-price-shops')
        self.assertEqual([r['name'] for r in res.data['results']], ['식당'])
        self.assertEqual(res.data['excluded_no_location'], 1)
        self.assertEqual(self.get('menu-options').data, [{'name': '김치찌개', 'shop_count': 1}])
        self.assertEqual(self.get('menu-options', radius_km=5).data[0]['shop_count'], 2)

    def test_response_does_not_repeat_location(self):
        query = self.get().data['query']
        self.assertEqual((query.get('lat'), query.get('lng'), query.get('place')), (None, None, None))
        self.assertNotIn('36.1000', self.get().content.decode())

    def test_bad_location(self):
        for params in [{'lat': '36.1001'}, {'lat': '50'}, {'lng': 'abc'}]:
            self.assertEqual(self.get(**params).status_code, 400, params)
        res = self.client.get('/api/v1/nearby/product-offers/', {'product': self.product.id, 'lat': '36.100'})
        self.assertEqual(res.status_code, 400)

    def test_filters_tell_if_location_search_is_ready(self):
        self.assertTrue(self.client.get('/api/v1/shops/filters/').data['has_location'])
        GoodPriceShop.objects.update(latitude=None, longitude=None)
        self.assertFalse(self.client.get('/api/v1/shops/filters/').data['has_location'])


STORES = """<response><body><items>
<item><entpId>1</entpId><entpName>이마트 구미점</entpName><entpTypeCode>LM</entpTypeCode><entpAreaCode>021100000</entpAreaCode>
<roadAddrBasic>경북 구미시  인동가산로 14</roadAddrBasic>{point}</item>
<item><entpId>2</entpId><entpName>GS25 본사</entpName><entpAreaCode>020100000</entpAreaCode>
<plmkAddrBasic>서울 강남구 역삼동</plmkAddrBasic></item>
</items></body></response>"""
PRODUCTS = '<response><body><items><item><goodId>100</goodId><goodName>생수</goodName></item></items></body></response>'
EMPTY = '<response><body><items></items></body></response>'


@override_settings(DATA_GO_KR_KEY='test-key')
class SaveStorePricesTests(TestCase):
    def fetch(self, dates, price=900, point='', **options):
        body = {'getStoreInfoSvc': STORES.replace('{point}', point), 'getProductInfoSvc': PRODUCTS, 'getStandardInfoSvc': EMPTY,
                'getProductPriceInfoSvc': f"""<response><body><items>
                <item><entpId>1</entpId><goodId>100</goodId><goodPrice>{price}</goodPrice><plusoneYn>Y</plusoneYn></item>
                <item><entpId>2</entpId><goodId>100</goodId><goodPrice>1500</goodPrice></item>
                </items></body></response>"""}
        with mock.patch('prices.client.get',
                        side_effect=lambda url, params=None: mock.Mock(status_code=200, text=body[url.rsplit('/', 1)[1]])):
            call_command('fetch_prices', dates=dates, stdout=mock.Mock(), **options)

    def test_stores_and_prices(self):
        self.fetch('20261211')
        self.fetch('20261211', price=800)  # 다시 받으면 새 값으로 바뀌고 중복 없음
        mart = Store.objects.get(source_id='1')
        self.assertEqual((mart.sido, mart.sigungu, mart.address), ('경상북도', '구미시', '경북 구미시 인동가산로 14'))
        self.assertTrue(mart.is_physical)
        self.assertFalse(Store.objects.get(source_id='2').is_physical)
        price = StoreProductPrice.objects.get(store=mart)
        self.assertEqual((price.price, price.is_sale, price.is_plus_one), (800, False, True))
        self.assertEqual(Store.objects.count(), 2)

    def test_keeps_last_two_surveys(self):
        self.fetch('20261211,20261127')
        self.fetch('20261113')
        days = StoreProductPrice.objects.order_by('surveyed_on').values_list('surveyed_on', flat=True).distinct()
        self.assertEqual([d.isoformat() for d in days], ['2026-11-27', '2026-12-11'])
        self.assertEqual(PriceSummary.objects.values('surveyed_on').distinct().count(), 3)  # 요약은 그대로

    def test_store_location(self):
        def location():
            store = Store.objects.get(source_id='1')
            return store.latitude, store.longitude
        with tempfile.TemporaryDirectory() as folder, override_settings(RAW_DATA_DIR=folder):
            self.fetch('20261211', point='<xMapCoord>1</xMapCoord><yMapCoord>1</yMapCoord>', stores_only=True)
            self.assertEqual(location(), (None, None))
            self.assertFalse(StoreProductPrice.objects.exists())
            path = Path(folder) / 'store_coords.csv'
            path.write_text('entpId,위도,경도\n1,36.11,128.42\n2,,\n', encoding='utf-8-sig')
            self.fetch('20261211', stores_only=True)
            self.assertEqual(location(), (Decimal('36.11'), Decimal('128.42')))
            path.unlink()
            self.fetch('20261211', stores_only=True)  # CSV 가 없어도 저장한 좌표는 그대로
            self.assertEqual(location(), (Decimal('36.11'), Decimal('128.42')))
            self.fetch('20261211', stores_only=True,
                       point='<xMapCoord>36.12</xMapCoord><yMapCoord>128.43</yMapCoord>')  # 원본 값이 먼저
            self.assertEqual(location(), (Decimal('36.12'), Decimal('128.43')))
            path.write_text('id,위도,경도\n', encoding='utf-8')
            with self.assertRaisesMessage(CommandError, 'entpId'):
                self.fetch('20261211', stores_only=True)


class ShopLocationTests(TestCase):
    def test_import_keeps_location_when_blank(self):
        head = '시도,시군,업종,업소명,주소,메뉴1,가격1'
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'shops.csv'
            for text in [f'{head},위도,경도\n경상북도,구미시,한식,식당,1번지,국밥,7000,128.3,36.1\n',
                         f'{head},위도,경도\n경상북도,구미시,한식,식당,1번지,국밥,7000,,\n',
                         f'{head}\n경상북도,구미시,한식,식당,1번지,국밥,7000\n']:
                path.write_text(text, encoding='utf-8')
                call_command('import_shops', str(path), stdout=mock.Mock())
                shop = GoodPriceShop.objects.get()
                self.assertEqual((shop.latitude, shop.longitude), (Decimal('36.1'), Decimal('128.3')))
