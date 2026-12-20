"""가격 계산: 매장 종류 추정, 대표 가격, 단위가격, 더 싼 상품 찾기, 메뉴 가격 정리"""
import re
from statistics import median

from django.db.models import Max

from .models import PriceSummary, Product

# 매장 이름으로 종류 추정 (위에서부터 처음 맞는 것). 'GS25' 가 'GS더프레시' 보다 먼저 오는 등 순서가 중요함
STORE_NAME_RULES = [
    ('convenience', ['이마트24', 'GS25', 'CU', '세븐일레븐', '미니스톱']),
    ('ssm', ['이마트에브리데이', '홈플러스익스프레스', '롯데슈퍼', 'GS더프레시', 'GS수퍼']),
    ('mart', ['이마트', '홈플러스', '롯데마트', '하나로마트', '코스트코', '트레이더스']),
    ('department', ['백화점']),
    ('market', ['시장']),
]

# 판매점 정보 API 의 업태 코드 → 매장 종류 (코드가 없거나 모르는 값이면 이름으로 추정)
STORE_TYPE_CODES = {
    'LM': 'mart', 'MT': 'mart',
    'SM': 'ssm', 'SS': 'ssm',
    'CS': 'convenience', 'CV': 'convenience',
    'DP': 'department', 'DS': 'department',
    'TR': 'market', 'MK': 'market',
}

UNIT_ALIASES = {
    'g': ('g', 1), 'kg': ('g', 1000), 'ml': ('ml', 1), 'l': ('ml', 1000),
    'ea': ('ea', 1), '개': ('ea', 1), '입': ('ea', 1), '매': ('ea', 1), '롤': ('ea', 1),
}

# 착한가격업소에서 '식당'으로 볼 업종 (데이터를 받은 뒤 필요하면 고침)
RESTAURANT_TYPES = ['한식', '중식', '경양식·일식', '일식', '양식', '기타외식업', '기타 외식업', '분식']

# 화면에서 고르는 업종 묶음 → 원본 업종 (원본은 DB에 그대로 둠, 12/19 유저테스트).
# '기타요식업'은 대표 메뉴가 대부분 커피·빵이라 베이커리와 묶고 '식당만'에는 넣지 않음
BUSINESS_GROUPS = {
    '한식': ['한식'],
    '중식': ['중식'],
    '일식·양식': ['일식', '양식', '경양식·일식'],
    '분식': ['분식'],
    '카페·빵집·기타 음식': ['기타요식업', '기타외식업', '기타 외식업', '베이커리'],
    '이·미용': ['미용업', '이용업', '이·미용', '이미용업'],
    '세탁': ['세탁업', '세탁'],
    '목욕': ['목욕업'],
    '숙박': ['숙박업'],
    '기타 서비스': ['기타비요식업'],
}
_GROUP_OF = {raw: group for group, raws in BUSINESS_GROUPS.items() for raw in raws}


def business_group(business_type):
    """원본 업종 → 화면 업종. 표에 없는 업종은 원본 이름 그대로"""
    return _GROUP_OF.get(business_type, business_type)


def business_group_options(business_types):
    """DB에 있는 원본 업종들 → 화면 선택지 (묶음 순서대로, 표에 없는 업종은 뒤에)"""
    found = {business_group(t) for t in business_types if t}
    known = [group for group in BUSINESS_GROUPS if group in found]
    return known + sorted(found - set(known))


def guess_store_type(name, type_code=''):
    code = (type_code or '').strip().upper()
    if code in STORE_TYPE_CODES:
        return STORE_TYPE_CODES[code]
    compact = re.sub(r'\s+', '', name or '')
    for store_type, keywords in STORE_NAME_RULES:
        if any(keyword in compact for keyword in keywords):
            return store_type
    return None


def normalize_volume(amount, unit):
    """('1.5', 'L') → (1500.0, 'ml'). 모르는 단위면 (None, '')"""
    try:
        value = float(str(amount).replace(',', ''))
    except (TypeError, ValueError):
        return None, ''
    key = (unit or '').strip().lower()
    if key not in UNIT_ALIASES or value <= 0:
        return None, ''
    base, factor = UNIT_ALIASES[key]
    return value * factor, base


def parse_menu_price(raw):
    """'6,000~8,000' → 6000 (낮은 값), '시가' → None"""
    numbers = re.findall(r'\d[\d,]*', str(raw or ''))
    values = [int(n.replace(',', '')) for n in numbers if n.replace(',', '')]
    values = [v for v in values if v > 0]
    return min(values) if values else None


def summarize_prices(rows):
    """rows: [(price, is_sale), ...] → 요약 dict"""
    prices = sorted(p for p, _ in rows)
    sale = [p for p, is_sale in rows if is_sale]
    return {
        'min_price': prices[0],
        'median_price': int(median(prices)),
        'max_price': prices[-1],
        'sale_min_price': min(sale) if sale else None,
        'store_count': len(prices),
    }


def latest_date(product):
    return product.summaries.aggregate(d=Max('surveyed_on'))['d']


def representative_price(product, on_date):
    """그 조사일의 매장 종류별 중간 가격 중 가장 낮은 값"""
    values = product.summaries.filter(surveyed_on=on_date).values_list('median_price', flat=True)
    return min(values) if values else None


def unit_price(price, product):
    """100g·100ml 당 가격 ('개'는 1개당)"""
    if not price or not product.volume:
        return None
    per = 1 if product.unit == 'ea' else 100
    return round(price / product.volume * per, 1)


def alternatives(product, limit=3):
    """같은 품목·단위, 같은 조사일에 단위가격이 더 낮고, 용량이 0.5~2배인 상품"""
    base_date = latest_date(product)
    if base_date is None or not product.volume:
        return base_date, None, []
    base_price = representative_price(product, base_date)
    base_unit = unit_price(base_price, product)
    if base_unit is None:
        return base_date, None, []

    candidates = (
        Product.objects.filter(
            kind=product.kind, unit=product.unit,
            volume__gte=product.volume * 0.5, volume__lte=product.volume * 2,
            summaries__surveyed_on=base_date,
        )
        .exclude(pk=product.pk).distinct()
    )
    found = []
    for candidate in candidates:
        price = representative_price(candidate, base_date)
        value = unit_price(price, candidate)
        if value is not None and value < base_unit:
            found.append({'product': candidate, 'price': price, 'unit_price': value})
    found.sort(key=lambda item: item['unit_price'])
    return base_date, {'price': base_price, 'unit_price': base_unit}, found[:limit]


def price_table(product):
    """가장 최근 조사일의 매장 종류별 가격"""
    base_date = latest_date(product)
    if base_date is None:
        return None, []
    rows = PriceSummary.objects.filter(product=product, surveyed_on=base_date)
    return base_date, rows
