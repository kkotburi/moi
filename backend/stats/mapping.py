"""우리 카테고리 ↔ 통계 항목 묶음표

통계 항목과 카테고리는 1:1로 맞지 않아 '묶음' 단위로만 비교합니다.
항목은 이름으로 찾습니다. (가계동향 '음식·숙박', 물가지수 '음식 및 숙박' 처럼 표기가 달라
공백·가운뎃점·'및'·쉼표를 지운 이름으로 비교)
"""
import re

GROUPS = [
    {
        'key': 'food_out', 'label': '외식·배달·카페',
        'categories': ['eating_out', 'delivery', 'cafe'],
        'household': ['음식숙박'],
        'price_index': ['음식숙박'],
    },
    # 12/22 카테고리 13종: 식료품과 생필품을 나눠 가계동향 항목과 1:1로 비교
    # (그 전 '생필품' 기록에는 식료품이 섞여 있어 생필품이 많게 나올 수 있음)
    {
        'key': 'food', 'label': '식료품',
        'categories': ['food'],
        'household': ['식료품비주류음료'],
        'price_index': ['식료품비주류음료'],
    },
    {
        'key': 'living', 'label': '생필품',
        'categories': ['groceries'],
        'household': ['가정용품가사서비스'],
        'price_index': ['가정용품가사서비스'],
    },
    {
        'key': 'transport', 'label': '교통',
        'categories': ['transport'],
        'household': ['교통', '교통운송'],  # 2019년 개편 뒤 표는 '07.교통 · 운송'
        'price_index': ['교통'],
    },
    {
        'key': 'housing', 'label': '주거·공과금',
        'categories': ['housing'],
        'household': ['주거수도광열'],
        'price_index': ['주거수도광열', '주택수도전기연료'],  # 물가지수 표기는 '주택, 수도, 전기 및 연료'
    },
    {
        'key': 'telecom', 'label': '통신',
        'categories': ['telecom'],
        'household': ['통신', '정보통신'],  # 개편 뒤 '08.정보통신'
        'price_index': ['통신', '정보통신'],
    },
    {
        'key': 'medical', 'label': '의료·병원',
        'categories': ['medical'],
        'household': ['보건'],
        'price_index': ['보건'],
    },
    {
        'key': 'education', 'label': '교육',
        'categories': ['education'],
        'household': ['교육'],
        'price_index': ['교육'],
    },
    {
        'key': 'culture', 'label': '문화·여가',
        'categories': ['culture'],
        'household': ['오락문화'],
        'price_index': ['오락문화'],
    },
]

TOTAL_INDEX_NAMES = ['총지수']


def normalize(name):
    """공백·가운뎃점·'및'·쉼표와 앞의 번호('01.', '11.')를 지운 이름"""
    return re.sub(r'[\s·ㆍ・,및]', '', re.sub(r'^\s*\d+\.', '', name or ''))


def all_household_names():
    return {n for g in GROUPS for n in g['household']}
