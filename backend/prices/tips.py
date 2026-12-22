"""시뮬레이션의 실제 절약 방법: 목표 금액 이하 메뉴가 있는 착한가격업소, 단위가격이 싼 참가격 상품

가계부에는 어떤 상품을 샀는지가 없어서, 카테고리마다 자주 사는 품목을 정해 두고 보여 줍니다. AI 는 쓰지 않습니다.
"""
import re
from collections import defaultdict
from statistics import median

from django.db.models import Max

from .models import PriceSummary
from .nearby import is_limited, menus_of, normalize_menu
from .services import BUSINESS_GROUPS, RESTAURANT_TYPES, business_group, unit_price

SHOP_LIMIT = 6
MIN_STORES = 5  # 몇 매장에서만 본 가격은 그 매장의 특가일 수 있어 비교에 쓰지 않음

# 카테고리 코드 → 찾아볼 업종
SHOP_TYPES = {
    'eating_out': RESTAURANT_TYPES,
    'cafe': BUSINESS_GROUPS['카페·빵집·기타 음식'],
}
# 카테고리 코드 → 참가격 품목 이름 (이 순서로 보여 줌). 식용유처럼 종류에 따라 값이 크게 다른 품목은 뺌
KINDS = {
    'food': ['계란', '우유', '쌀(백미)', '두부', '라면', '즉석밥', '콩나물'],
    'groceries': ['세탁세제(액체형)', '섬유유연제', '주방세제', '샴푸', '바디워시', '치약'],
}
# 사 먹는 대신 집에서 먹을 때 살 만한 품목
HOME_KINDS = {
    'cafe': ['커피믹스', '차', '캔커피'],
    'delivery': ['즉석밥', '라면', '냉동만두', '국.탕', '볶음밥', '카레'],
}


def shop_tips(code, max_price, region=None):
    """대표 메뉴가 max_price 이하인 착한가격업소. 같은 메뉴만 늘어놓지 않게 메뉴마다 가장 싼 곳부터 보여 줌"""
    types = SHOP_TYPES.get(code)
    if not types:
        return None
    found, total = [], 0
    if region:
        menus = menus_of(types).filter(order=1, shop__sido=region['sido'], shop__sigungu=region['sigungu'])
        menus = [m for m in menus.select_related('shop').order_by('price', 'shop_id')
                 if not is_limited(normalize_menu(m.name))]
        total = len(menus)
        found = [m for m in menus if m.price <= max_price]
    first, rest, seen = [], [], set()
    for menu in found:
        name = re.sub(r'\(.*', '', normalize_menu(menu.name))
        (rest if name in seen else first).append(menu)
        seen.add(name)
    picked = sorted((first + rest)[:SHOP_LIMIT], key=lambda m: (m.price, m.shop_id))
    return {
        'source': '행정안전부 착한가격업소 현황',
        'base_date': max((m.shop.base_date for m in picked), default=None),
        'need_region': region is None,
        'max_price': max_price,
        'total': total,  # 가격 조건을 빼고 이 지역에 있는 곳
        'count': len(found),
        'items': [{
            'shop_id': m.shop_id, 'name': m.shop.name, 'business_group': business_group(m.shop.business_type),
            'address': m.shop.address, 'menu_name': m.name, 'price': m.price,
        } for m in picked],
    }


def product_tips(code):
    """품목마다 단위가격이 가장 싼 상품과, 같은 품목 상품들의 중간 단위가격"""
    names = KINDS.get(code) or HOME_KINDS.get(code)
    if not names:
        return None
    # load_sample 의 예시 품목(SAMPLE-)은 실제 조사 가격이 아니라서 뺌
    rows = PriceSummary.objects.exclude(product__kind__code__startswith='SAMPLE')
    day = rows.aggregate(day=Max('surveyed_on'))['day']
    rows = rows.filter(surveyed_on=day, product__kind__name__in=names, product__volume__gt=0,
                       store_count__gte=MIN_STORES)
    cheapest = {}  # 상품마다 보통 가격이 가장 싼 매장 종류
    for row in rows.select_related('product__kind').order_by('median_price', 'store_type'):
        cheapest.setdefault(row.product_id, row)
    kinds = defaultdict(lambda: defaultdict(list))
    for row in cheapest.values():
        kinds[row.product.kind.name][row.product.unit].append((unit_price(row.median_price, row.product), row))

    items = []
    for name in names:
        # 단위가 섞인 품목은 상품이 가장 많은 단위끼리만 비교
        offers = max(kinds[name].values(), key=len, default=[])
        if len(offers) < 2:
            continue
        price, row = min(offers, key=lambda offer: (offer[0], offer[1].product_id))
        typical = round(median(value for value, _ in offers), 1)
        if price >= typical:
            continue
        product = row.product
        items.append({
            'kind': name, 'product_id': product.id, 'name': product.name, 'price': row.median_price,
            'store_type_display': row.get_store_type_display(), 'store_count': row.store_count,
            'unit_label': '1개' if product.unit == 'ea' else f'100{product.unit}',
            'unit_price': price, 'typical_unit_price': typical, 'compared': len(offers),
            'diff_rate': round((typical - price) / typical, 3),
        })
    return {
        'source': '한국소비자원 참가격', 'surveyed_on': day,
        'purpose': 'home' if code in HOME_KINDS else 'same',
        'items': items,
    }
