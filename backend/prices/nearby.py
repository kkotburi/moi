"""주변 절약 판매처 추천 (F1334): 메뉴 이름 맞추기, 후보 찾기, 정렬, 추천 이유

순위와 이유는 모두 여기서 계산하고 AI 는 쓰지 않습니다.
사용자 위치는 거리 계산에만 쓰고 DB·캐시·로그·응답 어디에도 남기지 않습니다.
"""
import re

from .geo import bounding_box, distance_km
from .models import GoodPriceShop, ShopMenu, Store, StoreProductPrice
from .services import BUSINESS_GROUPS, business_group

MIN_MENU_PRICE = 500  # 원본에 1원·6원처럼 잘못 적힌 값이 있어 이보다 싼 메뉴는 비교하지 않음
MENU_OPTION_LIMIT = 20
PRICE_WEIGHT, DISTANCE_WEIGHT = 0.6, 0.4  # 균형 추천의 점수 비중

# 대표어 → 같은 말로 보는 표기 (긴 말부터: '컷트'를 '컷'보다 먼저 바꿔야 함)
MENU_SYNONYMS = {
    '짜장': ['자장'],
    '커트': ['컷트', '컷'],
    '돈까스': ['돈가스', '돈카츠'],
    '파마': ['퍼머', '펌'],
    '찌개': ['찌게'],
}

# 특정 대상만 받는 요금이나 일부 시술. 섞이면 학생 커트·아동 목욕 요금이 최저가로 잡힘
# ('고등'은 '고등어구이'가 걸려서 '고등생'으로 둠)
LIMITED_WORDS = ['학생', '아동', '어린이', '소인', '유아', '미취학', '초등', '중고생', '고등생',
                 '청소년', '경로', '노인', '어르신', '군인', '앞머리']
GENERAL_WORDS = ['성인', '대인', '일반']  # 이 말이 있으면 위의 말이 있어도 누구나 받는 요금으로 봄


def normalize_menu(name):
    """공백을 빼고 동의어를 대표어로: '성인 컷트' → '성인커트'"""
    text = re.sub(r'\s+', '', name or '').lower()
    for word, others in MENU_SYNONYMS.items():
        for other in others:
            text = text.replace(other, word)
    return text


def is_limited(menu):
    """menu 는 normalize_menu 를 거친 이름"""
    return any(w in menu for w in LIMITED_WORDS) and not any(w in menu for w in GENERAL_WORDS)


def menu_matcher(query):
    """검색어 → 메뉴 이름(normalize_menu 를 거친 것)이 맞는지 보는 함수

    검색어에 '학생' 같은 말이 있으면 그 대상의 메뉴끼리만 비교합니다. ('학생 커트' → '커트(학생)'도 맞음)
    """
    rest = normalize_menu(query)
    wanted = [w for w in LIMITED_WORDS if w in rest]
    for word in wanted:
        rest = rest.replace(word, '')

    def matches(menu):
        if rest not in menu:
            return False
        return all(w in menu for w in wanted) if wanted else not is_limited(menu)
    return matches


# ------------------------------------------------------------------ 선택값 확인
def region_exists(sido, sigungu):
    where = {'sido': sido, 'sigungu': sigungu}
    return GoodPriceShop.objects.filter(**where).exists() or Store.objects.filter(**where).exists()


def business_types(picked):
    """업종 묶음이나 원본 업종 → 원본 업종들. 없는 업종이면 빈 목록"""
    if picked in BUSINESS_GROUPS:
        return BUSINESS_GROUPS[picked]
    return [picked] if GoodPriceShop.objects.filter(business_type=picked).exists() else []


# ------------------------------------------------------------------ 찾는 곳
# place 는 지역 {'sido', 'sigungu'} 또는 내 위치 {'lat', 'lng', 'radius_km'} (serializers.NearbyPlaceQuery)
def is_location(place):
    return 'lat' in place


def in_place(qs, place, prefix=''):
    """지역이면 그 시군구, 위치면 반경을 담는 상자 안. 정확한 반경은 _distance 로 다시 거름"""
    if not is_location(place):
        return qs.filter(**{f'{prefix}sido': place['sido'], f'{prefix}sigungu': place['sigungu']})
    south, north, west, east = bounding_box(place['lat'], place['lng'], place['radius_km'])
    return qs.filter(**{f'{prefix}latitude__range': (south, north), f'{prefix}longitude__range': (west, east)})


def _distance(place, spot):
    """위치 검색이면 떨어진 거리(km), 지역 검색이면 None"""
    if not is_location(place):
        return None
    return distance_km(place['lat'], place['lng'], spot.latitude, spot.longitude)


def _is_far(place, distance):
    return distance is not None and distance > place['radius_km']


def _spot(spot):
    """지도 마커에 쓸 판매처 좌표 (없으면 None)"""
    return {'latitude': spot.latitude and float(spot.latitude), 'longitude': spot.longitude and float(spot.longitude)}


def place_label(place):
    return f"{place['radius_km']}km 안" if is_location(place) else place['sigungu']


# ------------------------------------------------------------------ 추천
def menus_of(types):
    return ShopMenu.objects.filter(shop__business_type__in=types, price__gte=MIN_MENU_PRICE)


def place_menus(types, place):
    menus = in_place(menus_of(types), place, 'shop__').select_related('shop').order_by('shop_id', 'price', 'order')
    return [menu for menu in menus if not _is_far(place, _distance(place, menu.shop))]


def _score(price, lowest, distance, radius_km):
    """가격 0.6 + 거리 0.4. 최저가보다 50% 이상 비싸면 가격 점수는 0"""
    price_score = max(0, 1 - (price / lowest - 1) / 0.5)
    return price_score * PRICE_WEIGHT + (1 - distance / radius_km) * DISTANCE_WEIGHT


SORT_KEYS = {
    'cheapest': lambda row: (row['price'], row['distance'] or 0, row['id']),
    'nearest': lambda row: (row['distance'], row['price'], row['id']),
    'balanced': lambda row: (-row['score'], row['price'], row['distance'], row['id']),
}


def _reason(row, rows, my_price, label):
    """rows: 내가 낸 금액으로 거르기 전 후보들"""
    price, distance = row['price'], row['distance']
    if my_price:
        return f'내가 낸 {my_price:,}원보다 {my_price - price:,}원 싸요.'
    cheapest = min(rows, key=SORT_KEYS['cheapest'])
    lowest = cheapest['price']
    if len(rows) == 1:
        return f'{label} 중 가격이 있는 곳은 여기뿐이에요.'
    if lowest == max(r['price'] for r in rows):
        return f'{label} {len(rows)}곳의 가격이 같아요.'
    if price == lowest:
        return f'{label} {len(rows)}곳 중 가장 싸요.'
    closer = round(cheapest['distance'] - distance, 1) if distance is not None else 0
    if closer > 0:
        return f'최저가보다 {price - lowest:,}원 비싸지만 {closer}km 더 가까워요.'
    return f'최저가보다 {price - lowest:,}원 비싸요.'


def _rank(rows, place, mode, my_price, limit, label):
    """후보를 거르고 정렬해서 응답의 공통 부분을 만듦. rows 의 distance 는 반올림 전 거리"""
    found = [row for row in rows if not my_price or row['price'] < my_price]
    if is_location(place) and found:
        lowest = min(row['price'] for row in found)
        for row in found:
            row['score'] = _score(row['price'], lowest, row['distance'], place['radius_km'])
    found.sort(key=SORT_KEYS[mode])
    results = [{
        **{key: value for key, value in row.items() if key not in ('distance', 'score')},
        'saving': my_price - row['price'] if my_price else None,
        'reason': _reason(row, rows, my_price, label),
        # 위치 검색에서만 값이 있음
        'distance_km': None if row['distance'] is None else round(row['distance'], 1),
        'score': None if row['distance'] is None else round(row['score'], 3),
    } for row in found[:limit]]
    return {'count': len(found), 'excluded_by_price': len(rows) - len(found), 'results': results}


def product_offers(product, place, mode='cheapest', my_price=None, limit=10):
    prices = StoreProductPrice.objects.filter(product=product)
    day = prices.order_by('-surveyed_on').values_list('surveyed_on', flat=True).first()
    prices = prices.filter(surveyed_on=day, store__is_physical=True)
    rows = []
    for offer in in_place(prices, place, 'store__').select_related('store'):
        store, distance = offer.store, _distance(place, offer.store)
        if _is_far(place, distance):
            continue
        rows.append({
            'id': store.id, 'store_id': store.id, 'name': store.name,
            'store_type': store.store_type, 'store_type_display': store.get_store_type_display(),
            'address': store.address, **_spot(store), 'distance': distance,
            'price': offer.price, 'is_sale': offer.is_sale, 'is_plus_one': offer.is_plus_one,
        })
    return {
        'source': '한국소비자원 참가격', 'surveyed_on': day,
        **_rank(rows, place, mode, my_price, limit, f'{place_label(place)} 조사 매장'),
        'excluded_no_location': prices.filter(store__latitude=None).count() if is_location(place) else 0,
        'notice': '조사일 기준 가격이라 지금 판매가격과 다를 수 있어요.',
    }


def shops_without_location(types, matches):
    """좌표가 없어 위치 검색에 나올 수 없는 업소 수 (전국, 같은 메뉴를 파는 곳)"""
    menus = menus_of(types).filter(shop__latitude=None).values_list('shop_id', 'name')
    return len({shop_id for shop_id, name in menus if matches(normalize_menu(name))})


def shop_offers(types, query, place, mode='cheapest', my_price=None, limit=10):
    """업소마다 맞는 메뉴 중 가장 싼 것 하나"""
    matches = menu_matcher(query)
    rows = {}
    for menu in place_menus(types, place):
        if menu.shop_id in rows or not matches(normalize_menu(menu.name)):
            continue
        shop = menu.shop
        rows[shop.id] = {
            'id': shop.id, 'shop_id': shop.id, 'name': shop.name, 'business_group': business_group(shop.business_type),
            'address': shop.address, **_spot(shop), 'distance': _distance(place, shop),
            'menu_name': menu.name, 'price': menu.price, 'base_date': shop.base_date,
        }
    dates = [row['base_date'] for row in rows.values()]
    label = f"{place_label(place)}에서 이 메뉴를 파는 착한가격업소"
    return {
        'source': '행정안전부 착한가격업소 현황', 'base_date': max(dates) if dates else None,
        **_rank(list(rows.values()), place, mode, my_price, limit, label),
        'excluded_no_location': shops_without_location(types, matches) if is_location(place) else 0,
        'notice': '기준일의 가격이라 지금 가격과 다를 수 있어요.',
    }


def menu_options(types, place):
    """그곳에 있는 메뉴 이름과, 그 이름으로 검색하면 나오는 업소 수 (많은 순)"""
    menus = [(menu.shop_id, normalize_menu(menu.name)) for menu in place_menus(types, place)]
    names = {re.sub(r'\(.*?\)|\(.*$', '', name) for _, name in menus if not is_limited(name)}
    options = []
    for name in names:
        if not name:
            continue
        matches = menu_matcher(name)
        options.append({'name': name, 'shop_count': len({shop for shop, menu in menus if matches(menu)})})
    options.sort(key=lambda option: (-option['shop_count'], option['name']))
    return options[:MENU_OPTION_LIMIT]
