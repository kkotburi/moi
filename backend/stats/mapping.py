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
    {
        'key': 'living', 'label': '생필품',
        'categories': ['groceries'],
        'household': ['식료품비주류음료', '가정용품가사서비스'],
        'price_index': ['식료품비주류음료', '가정용품가사서비스'],
    },
    {
        'key': 'transport', 'label': '교통',
        'categories': ['transport'],
        'household': ['교통', '교통운송'],  # 2019년 개편 뒤 표는 '07.교통 · 운송'
        'price_index': ['교통'],
    },
    {
        'key': 'telecom', 'label': '통신',
        'categories': ['telecom'],
        'household': ['통신', '정보통신'],  # 개편 뒤 '08.정보통신'
        'price_index': ['통신', '정보통신'],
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
