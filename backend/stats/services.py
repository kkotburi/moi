"""또래 소비 비교, 나의 물가상승률 계산"""
from collections import defaultdict
from datetime import date

from django.db.models import Max

from ledger.services import summarize

from .mapping import GROUPS, TOTAL_INDEX_NAMES, normalize
from .models import HouseholdSpending, PriceIndex

DAYS_PER_MONTH = 30


def _my_amounts_by_group(summary):
    by_code = {row['code']: row['amount'] for row in summary['by_category']}
    mapped_codes = {code for g in GROUPS for code in g['categories']}
    amounts = {g['key']: sum(by_code.get(code, 0) for code in g['categories']) for g in GROUPS}
    excluded = [row['name'] for row in summary['by_category'] if row['code'] not in mapped_codes]
    return amounts, excluded


def benchmark(user, start, end):
    """같은 가구원 수 가구의 월평균 지출과 내 지출(30일 환산)을 묶음별로 비교"""
    summary = summarize(user, start, end)
    size = min(user.household_size or 1, 3)
    year = HouseholdSpending.objects.filter(household_size=size).aggregate(y=Max('year'))['y']
    if year is None:
        return {'available': False, 'message': '가계동향조사 데이터가 아직 없어요.'}

    stats = defaultdict(int)
    source = ''
    for row in HouseholdSpending.objects.filter(year=year, household_size=size):
        stats[normalize(row.item_name)] += row.monthly_amount
        source = row.source
    mine, excluded = _my_amounts_by_group(summary)
    factor = DAYS_PER_MONTH / summary['days']
    groups = []
    for group in GROUPS:
        average = sum(stats.get(name, 0) for name in group['household'])
        if not average:
            continue
        my_monthly = round(mine[group['key']] * factor)
        groups.append({
            'key': group['key'], 'label': group['label'],
            'my_monthly': my_monthly, 'average': average,
            'diff_rate': round(my_monthly / average - 1, 4),
        })
    return {
        'available': True, 'year': year, 'household_size': size, 'source': source,
        'start': summary['start'], 'end': summary['end'], 'days': summary['days'],
        'groups': groups, 'excluded_categories': excluded,
    }


def _index_values(names, month):
    """이름이 맞는 항목들의 (이번 달 평균 지수, 1년 전 같은 달 평균 지수)"""
    wanted = set(names)
    year_ago = date(month.year - 1, month.month, 1)
    now_values, ago_values = [], []
    for row in PriceIndex.objects.filter(year_month__in=[month, year_ago]):
        if normalize(row.item_name) in wanted:
            (now_values if row.year_month == month else ago_values).append(float(row.value))
    if not now_values or not ago_values:
        return None
    return sum(now_values) / len(now_values), sum(ago_values) / len(ago_values)


def yoy(names, month):
    values = _index_values(names, month)
    if values is None:
        return None
    now, ago = values
    return round(now / ago - 1, 4)


def inflation(user, start, end):
    """나의 물가상승률 = Σ(내 지출 비율 × 묶음 물가상승률). 묶을 수 없는 카테고리는 빼고 비율을 다시 100%로."""
    total_rows = [r for r in PriceIndex.objects.values('item_name', 'year_month')
                  if normalize(r['item_name']) in TOTAL_INDEX_NAMES]
    if not total_rows:
        return {'available': False, 'message': '물가지수 데이터가 아직 없어요.'}
    month = max(r['year_month'] for r in total_rows)
    overall = yoy(TOTAL_INDEX_NAMES, month)

    summary = summarize(user, start, end)
    mine, excluded = _my_amounts_by_group(summary)
    groups, weighted_total = [], 0
    for group in GROUPS:
        rate = yoy(group['price_index'], month)
        if rate is None:
            continue
        groups.append({'key': group['key'], 'label': group['label'], 'rate': rate, 'amount': mine[group['key']]})
        weighted_total += mine[group['key']]

    my_rate = None
    if weighted_total:
        for g in groups:
            g['weight'] = round(g['amount'] / weighted_total, 4)
        my_rate = round(sum(g['weight'] * g['rate'] for g in groups), 4)
    return {
        'available': True, 'base_month': month.strftime('%Y-%m'),
        'overall_rate': overall, 'my_rate': my_rate,
        'groups': groups, 'excluded_categories': excluded,
        'start': summary['start'], 'end': summary['end'],
    }
