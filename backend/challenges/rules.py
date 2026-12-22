"""챌린지 규칙 시뮬레이션 (카테고리 하나 이상 + 규칙 하나 → 예상 절약액)

규칙 3종 (가계부에는 수량이 없어 '결제 건' 단위로 셉니다)
- max_unit_price  : 결제 1건 최고가 ≤ X원
- max_count       : 하루 결제 횟수 ≤ N회 (0 = 결제 없는 날)
- max_daily_amount: 하루 지출 합계 ≤ X원

기준 데이터(baseline)는 두 가지로 만듭니다. 계산 함수는 같은 것을 씁니다.
- 내역 기반: 회원의 가계부에서 해당 카테고리 결제를 날짜별로 집계
- 간편 입력: 하루 평균 결제 횟수 × 결제 1건 평균 금액 (매일 같은 패턴이라고 가정)

카테고리를 여러 개 고르면 지출을 모두 합쳐 규칙 하나로 계산합니다. (내역 기반만, 결제 1건 상한은 제외)

줄인 결제는 그냥 사라지지 않고 다른 것으로 대신한다고 봅니다 (외식을 안 하면 집밥 재료비가 듦).
예상 지출 = 규칙대로 쓴 돈 + 줄인 결제 수 × 대체 비용 (기본값 SUBSTITUTES, 직접 입력, 대체 없음)

하루 결제 횟수 상한은 날짜마다 그날의 평균 금액으로 계산합니다. 어떤 결제를 줄일지는 알 수 없기 때문입니다.

금액은 중간에 반올림하지 않고(Fraction) 마지막에 원 단위로 반올림(0.5는 올림)합니다.
한 달·1년·챌린지 기간처럼 늘려 잡은 금액은 어림값이라 rough() 로 크게 반올림합니다.
"""
from collections import defaultdict
from datetime import timedelta
from fractions import Fraction
from math import ceil, floor
from statistics import median

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from common.limits import MAX_AMOUNT
from common.period import passed_days

from ledger.models import Category, Expense
from ledger.patterns import ESSENTIAL_CODES, fixed_cost_codes
from stats.mapping import GROUPS
from stats.services import benchmark

MAX_UNIT_PRICE = 'max_unit_price'
MAX_COUNT = 'max_count'
MAX_DAILY_AMOUNT = 'max_daily_amount'
RULE_TYPES = (MAX_UNIT_PRICE, MAX_COUNT, MAX_DAILY_AMOUNT)
RULE_LABELS = {
    MAX_UNIT_PRICE: '결제 1건 가격 상한',
    MAX_COUNT: '하루 결제 횟수 상한',
    MAX_DAILY_AMOUNT: '하루 지출 상한',
}
STEPS = {MAX_UNIT_PRICE: 100, MAX_COUNT: 1, MAX_DAILY_AMOUNT: 100}  # 금액 규칙은 100원 단위로 통일 (12/19 유저테스트)
MIN_VALUES = {MAX_UNIT_PRICE: 100, MAX_COUNT: 0, MAX_DAILY_AMOUNT: 0}
ASSUMPTIONS = {
    MAX_UNIT_PRICE: '목표보다 비싼 결제를 목표 가격의 다른 것으로 바꾼다고 가정해요.',
    MAX_COUNT: '모든 날 목표를 지킨다고 가정해요. 어떤 결제를 줄일지는 알 수 없어, 줄인 결제는 그날 평균 금액으로 봐요.',
    MAX_DAILY_AMOUNT: '모든 날 목표를 지킨다고 가정해요.',
}
# 줄인 결제 1건을 대신할 때 드는 돈 (카테고리 code → (대신 하는 것, 1회 비용 원)). 없으면 대체 비용 0
# 금액은 서비스가 정한 어림값: 집밥 한 끼 재료비 약 4,000원, 집에서 타 먹는 커피·간식 약 500원
SUBSTITUTES = {
    'eating_out': ('집밥·도시락', 4000),
    'delivery': ('집밥', 4000),
    'cafe': ('집에서 타 먹는 커피·간식', 500),
}
SUBSTITUTE_DEFAULT, SUBSTITUTE_CUSTOM, SUBSTITUTE_NONE = 'default', 'custom', 'none'
SUBSTITUTE_MODES = (SUBSTITUTE_DEFAULT, SUBSTITUTE_CUSTOM, SUBSTITUTE_NONE)
MAX_SUBSTITUTE_COST = 1_000_000  # 직접 입력하는 1회 대체 비용의 최대 (간편 입력의 결제 1건 금액과 같음)

# 기록이 충분한지 보는 결제 건수 (통계 기준이 아니라 서비스가 정한 값): 1~4건 부족, 5~14건 참고, 15건 이상 충분
QUALITY_FAIR, QUALITY_GOOD = 5, 15
DAYS_PER_MONTH = 30
DAYS_PER_YEAR = 365
CHALLENGE_DAYS = (7, 14, 30)  # 챌린지 만들기에서 고르는 기간

# 챌린지에 저장하는 규칙값 (최소, 최대, 단위)
RULE_VALUE_LIMITS = {
    MAX_UNIT_PRICE: (100, MAX_AMOUNT, 100),
    MAX_COUNT: (0, 100, 1),
    MAX_DAILY_AMOUNT: (0, MAX_AMOUNT, 100),
}
# 하루 기록값의 최대 (원 또는 회)
LOG_VALUE_MAX = {MAX_UNIT_PRICE: MAX_AMOUNT, MAX_COUNT: 100, MAX_DAILY_AMOUNT: MAX_AMOUNT}
LOG_VALUE_LABELS = {
    MAX_UNIT_PRICE: '그날 가장 비싼 결제 1건 (원)',
    MAX_COUNT: '그날 결제 횟수 (회)',
    MAX_DAILY_AMOUNT: '그날 지출 합계 (원)',
}


def won(value):
    """원 단위 반올림 (0 이상 값에서 0.5는 올림)"""
    return floor(Fraction(value) + Fraction(1, 2))


def rough(value):
    """어림 금액: 1만 원 미만은 100원, 100만 원 미만은 1,000원, 그 이상은 1만 원 단위로 반올림 (0.5는 올림)"""
    value = Fraction(value)
    size = abs(value)
    unit = 100 if size < 10000 else 1000 if size < 1000000 else 10000
    sign = -1 if value < 0 else 1
    return sign * won(size / unit) * unit


# ------------------------------------------------------------------ 기준 데이터
def categories_label(categories):
    """'외식' / '외식, 배달' / '외식 외 2개' (이름에 가운뎃점이 있어 쉼표로 이음)"""
    names = [c.name for c in categories]
    return ', '.join(names) if len(names) <= 2 else f'{names[0]} 외 {len(names) - 1}개'


def ledger_baseline(user, categories, start, end):
    """categories: 카테고리 목록. 여러 개면 지출을 합쳐서 집계합니다."""
    rows = list(Expense.objects.counted(user, start, end).filter(category__in=categories).values_list(
        'spent_on', 'amount', 'category_id'))
    payments = [amount for _day, amount, _category in rows]
    by_category = defaultdict(list)
    daily = defaultdict(lambda: {'count': 0, 'amount': 0, 'max_amount': 0, 'shares': {}})
    codes = {c.id: c.code for c in categories}
    for day, amount, category_id in rows:
        by_category[category_id].append(amount)
        d = daily[day]
        d['count'] += 1
        d['amount'] += amount
        d['max_amount'] = max(d['max_amount'], amount)
        share = d['shares'].setdefault(codes[category_id], [0, 0])  # 그날 카테고리별 [결제 수, 지출]
        share[0] += 1
        share[1] += amount
    return {
        'source': 'ledger', 'categories': categories, 'start': start, 'end': end,
        'days': passed_days(start, end),
        'base_cost': Fraction(sum(payments)), 'count': Fraction(len(payments)),
        'payments': payments, 'daily': dict(daily),
        # 결제가 있는 카테고리별 (카테고리 code, 결제 수, 지출). 대체 비용 계산에 씀
        'shares': [(c.code, Fraction(len(by_category[c.id])), Fraction(sum(by_category[c.id])))
                   for c in categories if c.id in by_category],
        'basis_label': f'{categories_label(categories)} 가계부 기준',
    }


def quick_baseline(category, start, end, daily_count, unit_price):
    """daily_count: 하루 평균 결제 횟수(Decimal, 0.1 단위), unit_price: 결제 1건 평균 금액(원)"""
    days = (end - start).days + 1
    per_day = Fraction(daily_count)
    count = per_day * days
    return {
        'source': 'quick', 'categories': [category], 'start': start, 'end': end, 'days': days,
        'base_cost': count * unit_price, 'count': count,
        'daily_count': per_day, 'unit_price': Fraction(unit_price),
        'shares': [(category.code, count, count * unit_price)],
        'basis_label': '입력값 기준 · 매일 같은 패턴 가정',
    }


def is_future(baseline):
    """가계부 기준인데 기간 전체가 미래인지 (예정 지출은 합계에 넣지 않아 계산할 기록이 없음)"""
    return baseline['source'] == 'ledger' and baseline['start'] > timezone.localdate()


def unit_price(baseline):
    if baseline['source'] == 'quick':
        return baseline['unit_price']
    return baseline['base_cost'] / baseline['count'] if baseline['count'] else None


# ------------------------------------------------------------------ 목표 범위
def _peaks(baseline):
    """(결제 1건 최고가, 하루 최대 결제 횟수, 하루 최대 지출)"""
    if baseline['source'] == 'quick':
        per_day = baseline['daily_count']
        return baseline['unit_price'], ceil(per_day), per_day * baseline['unit_price']
    daily = baseline['daily'].values()
    return (
        Fraction(max(baseline['payments'], default=0)),
        max((d['count'] for d in daily), default=0),
        Fraction(max((d['amount'] for d in daily), default=0)),
    )


def _largest_step_below(limit, step):
    """limit 보다 작은 가장 큰 step 의 배수 (limit 은 Fraction 가능)"""
    return (ceil(limit) - 1) // step * step


FIXED_COST_REASON = ('고정비로 정한 카테고리는 요금제·계약을 바꿔야 줄어서, 결제 습관 규칙으로는 계산하지 않아요. '
                     '(고정비는 가계부에서 바꿀 수 있어요)')


ESSENTIAL_REASON = '의료·병원비처럼 꼭 필요한 지출은 아낄 대상으로 보지 않아서, 절약 규칙으로 계산하지 않아요.'


def fixed_cost_error(category, user=None):
    """줄이기 규칙을 쓸 수 없는 카테고리면 이유 문장, 아니면 None (12/19 회의: 고정비는 백엔드에서도 막음)

    user 가 고정비로 보는 카테고리, 또는 줄이지 않는 지출(의료·병원)
    """
    if category is None:
        return None
    if category.code in ESSENTIAL_CODES:
        return ESSENTIAL_REASON
    return FIXED_COST_REASON if category.code in fixed_cost_codes(user) else None


FUTURE_REASON = '아직 오지 않은 기간이라 계산할 기록이 없어요. 오늘까지의 기간을 골라 주세요.'
MIXED_PRICE_REASON = '카테고리마다 가격대가 달라서, 이 규칙은 카테고리를 하나만 골랐을 때 쓸 수 있어요.'


def rule_ranges(baseline, user=None):
    """규칙별 선택 범위. 지금보다 줄어드는 값만 고를 수 있게 상한을 정합니다."""
    several = len(baseline['categories']) > 1
    fixed = next(filter(None, (fixed_cost_error(c, user) for c in baseline['categories'])), None)
    if fixed:
        return {t: {'available': False, 'reason': fixed} for t in RULE_TYPES}
    if not baseline['count']:
        reason = (FUTURE_REASON if is_future(baseline)
                  else '이 기간에 고른 카테고리의 결제 기록이 없어요.' if several
                  else '이 기간에 이 카테고리 결제 기록이 없어요. 간편 입력으로 계산해 보세요.')
        return {t: {'available': False, 'reason': reason} for t in RULE_TYPES}
    top_price, top_count, top_daily = _peaks(baseline)
    ranges = {}

    high = _largest_step_below(top_price, STEPS[MAX_UNIT_PRICE])
    ranges[MAX_UNIT_PRICE] = (
        {'available': True, 'min': MIN_VALUES[MAX_UNIT_PRICE], 'max': high, 'step': STEPS[MAX_UNIT_PRICE]}
        if high >= MIN_VALUES[MAX_UNIT_PRICE]
        else {'available': False, 'reason': '결제 금액이 이미 낮아 이 규칙으로 줄일 여지가 없어요.'}
    )
    if several:
        ranges[MAX_UNIT_PRICE] = {'available': False, 'reason': MIXED_PRICE_REASON}
    ranges[MAX_COUNT] = {'available': True, 'min': 0, 'max': top_count - 1, 'step': 1}
    ranges[MAX_DAILY_AMOUNT] = {
        'available': True, 'min': 0, 'max': _largest_step_below(top_daily, STEPS[MAX_DAILY_AMOUNT]),
        'step': STEPS[MAX_DAILY_AMOUNT],
    }
    return ranges


def check_value(ranges, rule_type, value):
    r = ranges[rule_type]
    if not r['available']:
        raise ValidationError({'rule_value': r['reason']})
    if not r['min'] <= value <= r['max'] or (value - r['min']) % r['step']:
        raise ValidationError({'rule_value': (
            f"{r['min']:,} ~ {r['max']:,} 사이에서 {r['step']:,} 단위로 정해 주세요.")})


# ------------------------------------------------------------------ 계산
def spent_cost(baseline, rule_type, value):
    """규칙을 지켰을 때 이 카테고리에 쓰는 돈 (반올림 전 Fraction, 대체 비용 빼고)"""
    days = baseline['days']
    if baseline['source'] == 'quick':
        per_day, price = baseline['daily_count'], baseline['unit_price']
        if rule_type == MAX_UNIT_PRICE:
            return baseline['count'] * min(price, value)
        if rule_type == MAX_COUNT:
            return days * min(per_day, value) * price
        return days * min(per_day * price, value)

    daily = baseline['daily'].values()
    if rule_type == MAX_UNIT_PRICE:
        return Fraction(sum(min(amount, value) for amount in baseline['payments']))
    if rule_type == MAX_COUNT:
        return sum((min(d['count'], value) * Fraction(d['amount'], d['count']) for d in daily), Fraction(0))
    return Fraction(sum(min(d['amount'], value) for d in daily))


def _default_unit(shares):
    """대체 비용 기본값 → (대신 하는 것들, 결제 1건당 비용, 상한에 걸렸는지). shares: [(code, 결제 수, 지출)]

    카테고리가 여러 개면 어느 결제를 줄일지 알 수 없어, 결제 수 비율대로 줄인다고 보고 평균 냅니다.
    1회 비용은 그 카테고리의 결제 1건 평균을 넘지 않게 해서, 기본값으로는 절약액이 0 아래로 내려가지 않습니다.
    """
    labels, total, capped = [], Fraction(0), False
    for code, count, amount in shares:
        if code in SUBSTITUTES:
            label, cost = SUBSTITUTES[code]
            average = Fraction(amount) / count
            labels.append(label)
            total += count * min(cost, average)
            capped = capped or average < cost
    return labels, total / sum(count for _code, count, _amount in shares), capped


def _removed_groups(baseline, rule_type, value):
    """줄인 결제 → [(줄인 결제 수, 그 결제가 속한 shares)]

    내역 기반의 횟수 상한은 날짜마다 실제로 줄어든 건수를 셉니다.
    하루 지출 상한은 줄어든 금액 ÷ 결제 1건 평균으로 어림합니다. (간편 입력의 횟수 상한도 평균 횟수라 어림값)
    """
    if rule_type == MAX_COUNT and baseline['source'] == 'ledger':
        return [(Fraction(d['count'] - value), [(code, *share) for code, share in d['shares'].items()])
                for d in baseline['daily'].values() if d['count'] > value]
    price = unit_price(baseline)
    removed = (baseline['base_cost'] - spent_cost(baseline, rule_type, value)) / price if price else 0
    return [(removed, baseline['shares'])] if removed > 0 else []


def substitute(baseline, rule_type, value, options=None):
    """줄인 결제를 대신하는 비용. 대신하는 것이 없으면 None

    options: {'mode': 'default' | 'custom' | 'none', 'unit_cost': 직접 입력한 1회 비용}. 없으면 기본값
    결제 1건 상한은 '목표 가격의 다른 것으로 바꾼다'는 가정이라 이미 대신한 셈이어서, 어떤 설정이든 더하지 않습니다.
    직접 입력한 비용은 낮추지 않으므로, 줄인 지출보다 비싸면 절약액이 음수(지출 증가)가 됩니다.
    """
    mode = (options or {}).get('mode', SUBSTITUTE_DEFAULT)
    if rule_type == MAX_UNIT_PRICE or mode == SUBSTITUTE_NONE:
        return None
    groups = _removed_groups(baseline, rule_type, value)
    if not groups:
        return None
    removed = sum(count for count, _shares in groups)
    labels, capped = {}, False  # labels 는 순서를 지키는 집합으로 씀
    if mode == SUBSTITUTE_CUSTOM:
        labels['직접 정한 대체 소비'] = True
        cost = removed * options['unit_cost']
    else:
        cost = Fraction(0)
        for count, shares in groups:
            names, unit, limited = _default_unit(shares)
            labels.update(dict.fromkeys(names))
            cost += count * unit
            capped = capped or limited
        if not labels:
            return None
    names = [label for label, _cost in SUBSTITUTES.values() if label in labels] or list(labels)
    exact = rule_type == MAX_COUNT and baseline['source'] == 'ledger'
    return {
        'mode': mode, 'label': names[0] if len(names) == 1 else f'{names[0]} 등',
        'unit_cost': cost / removed, 'count': removed, 'cost': cost, 'capped': capped,
        # reduced_transactions: 가계부에서 실제로 줄어든 결제 수 / estimated: 금액이나 평균 횟수로 어림한 수
        'count_basis': 'reduced_transactions' if exact else 'estimated',
        'averaged': mode == SUBSTITUTE_DEFAULT and (capped or len(baseline['shares']) > 1),
    }


def rule_value_error(rule_type, value):
    """챌린지에 저장할 규칙값이 맞지 않으면 이유, 맞으면 None"""
    low, high, step = RULE_VALUE_LIMITS[rule_type]
    if not low <= value <= high or (value - low) % step:
        return f'{low:,} ~ {high:,} 사이에서 {step:,} 단위로 정해 주세요.'
    return None


def challenge_saving(result, days, challenge_days):
    """조회 기간의 하루 평균 예상 절약액을 챌린지 기간에 적용 (어림값)"""
    return rough(Fraction(result['saving'] * challenge_days, days))


def rule_text(category_name, rule_type, value):
    if rule_type == MAX_UNIT_PRICE:
        return f'{category_name} 결제 1건 {value:,}원 이하'
    if rule_type == MAX_COUNT:
        return f'{category_name} 결제 없는 날' if value == 0 else f'{category_name} 하루 {value}회 이하'
    return f'{category_name} 하루 {value:,}원 이하'


def simulate(baseline, rule_type, value, substitute_options=None):
    """기준 지출·예상 지출·절약액 (원 단위). 절약액 = 반올림한 기준 지출 − 반올림한 예상 지출

    화면의 식이 1원도 어긋나지 않게, 유지 지출은 반올림한 예상 지출 − 반올림한 대체 비용으로 정합니다.
    기준 지출 − 유지 지출 = 지출 감소액(gross_saving), 지출 감소액 − 대체 비용 = 절약액(saving)
    """
    base = won(baseline['base_cost'])
    sub = substitute(baseline, rule_type, value, substitute_options)
    sub_cost = won(sub['cost']) if sub else 0
    expected = won(spent_cost(baseline, rule_type, value) + (sub['cost'] if sub else 0))
    spent = expected - sub_cost
    saving = base - expected
    days = baseline['days']
    assumption = ASSUMPTIONS[rule_type]
    if sub:
        average = '평균 ' if sub['averaged'] else ''
        assumption += (f" 줄인 결제는 {sub['label']}(1회 {average}{won(sub['unit_cost']):,}원)로 "
                       '대신한다고 보고 그 비용을 뺐어요.')
    return {
        'rule_type': rule_type,
        'rule_value': value,
        'rule_text': rule_text(categories_label(baseline['categories']), rule_type, value),
        'base_cost': base,
        'spent_cost': spent,
        'gross_saving': base - spent,
        'expected_cost': expected,
        'saving': saving,  # 직접 입력한 대체 비용이 크면 음수 (지출 증가)
        'saving_rate': round(saving / base, 4) if base else 0,
        'daily_saving': round(saving / days, 2),
        'monthly_saving': rough(Fraction(saving * DAYS_PER_MONTH, days)),
        'yearly_saving': rough(Fraction(saving * DAYS_PER_YEAR, days)),
        # 줄인 결제를 대신하는 비용 (화면의 계산식에 씀). 없으면 None
        'substitute': None if sub is None else {
            'mode': sub['mode'], 'label': sub['label'], 'unit_cost': won(sub['unit_cost']),
            'count': round(float(sub['count']), 1), 'count_basis': sub['count_basis'],
            'cost': sub_cost, 'capped': sub['capped'],
        },
        'assumption': assumption,
    }


# ------------------------------------------------------------------ 비교 통계
def comparison(user, baseline):
    """고른 카테고리가 가계동향 묶음과 똑같을 때만 비교합니다. (예: 외식·배달·카페를 모두 고르면 '음식·숙박'과 비교)"""
    codes = {c.code for c in baseline['categories']}
    group = next((g for g in GROUPS if set(g['categories']) == codes), None)
    if group is None:
        return {'available': False, 'message': (
            '이 카테고리만 따로 비교할 통계가 없어요.' if len(codes) == 1 else '고른 카테고리와 똑같이 묶인 통계가 없어요.')}
    data = benchmark(user, baseline['start'], baseline['end'])
    row = next((g for g in data.get('groups', []) if g['key'] == group['key']), None) if data['available'] else None
    if row is None:
        return {'available': False, 'message': data.get('message') or '비교할 통계가 아직 없어요.'}
    my_monthly = won(baseline['base_cost'] * DAYS_PER_MONTH / baseline['days'])
    return {
        'available': True, 'label': group['label'], 'source': data['source'] or '가계동향조사',
        'year': data['year'], 'household_size': data['household_size'],
        'my_monthly': my_monthly, 'average': row['average'],
        'diff': my_monthly - row['average'],
        'diff_rate': round(my_monthly / row['average'] - 1, 4),  # 평균이 0인 묶음은 benchmark 에서 빠짐
    }


def describe_period(baseline):
    """고른 기간과 실제로 분석한 기간. 가계부 기준은 오늘까지만 분석하고, 기간 전체가 미래면 0일"""
    start, end = baseline['start'], baseline['end']
    future = is_future(baseline)
    effective_end = end if baseline['source'] == 'quick' else min(end, timezone.localdate())
    return {
        'requested_days': (end - start).days + 1,
        'effective_days': 0 if future else baseline['days'],
        'effective_end': None if future else effective_end.isoformat(),
    }


def data_quality(baseline):
    """가계부 기록이 충분한지. 간편 입력은 기록이 아니라 가정이라 None"""
    if baseline['source'] == 'quick':
        return None
    count = len(baseline['payments'])
    warnings = []
    if is_future(baseline):
        level, warnings = 'none', [FUTURE_REASON]
    elif not count:
        # 기록이 없다고 해서 쓰지 않은 것은 아님
        level, warnings = 'none', ['이 기간에 적은 결제 기록이 없어요. 실제로 쓰지 않았다는 뜻은 아니에요.']
    elif count < QUALITY_FAIR:
        level, warnings = 'low', [f'결제 기록이 {count}건뿐이라 평소 소비와 다를 수 있어요. 늘려 잡은 금액은 참고만 해 주세요.']
    else:
        level = 'fair' if count < QUALITY_GOOD else 'good'
    return {'level': level, 'transaction_count': count, 'active_days': len(baseline['daily']), 'warnings': warnings}


def describe_baseline(baseline):
    price = unit_price(baseline)
    count = baseline['count']
    active_days = len(baseline['daily']) if baseline['source'] == 'ledger' else baseline['days']
    return {
        'source': baseline['source'],
        'basis_label': baseline['basis_label'],
        'base_cost': won(baseline['base_cost']),
        'count': int(count) if count.denominator == 1 else round(float(count), 1),
        'unit_price': None if price is None else won(price),
        'daily_count': round(float(count / baseline['days']), 2),
        'weekly_count': round(float(count * 7 / baseline['days']), 1),
        'active_days': active_days,
        'active_day_average': won(baseline['base_cost'] / active_days) if active_days else None,  # 결제한 날의 하루 평균
    }


CHART_MAX_DAYS = 45  # 이보다 길면 하루가 아니라 일주일씩 묶어 막대 수를 줄임


def spending_chart(baseline):
    """날짜별 지출 막대에 쓸 값. 기록이 없는 날도 0으로 채움. 간편 입력은 실제 기록이 아니라 None"""
    if baseline['source'] == 'quick' or not baseline['count']:
        return None
    size = 1 if baseline['days'] <= CHART_MAX_DAYS else 7
    last = baseline['start'] + timedelta(baseline['days'] - 1)
    points = []
    for offset in range(0, baseline['days'], size):
        first = baseline['start'] + timedelta(offset)
        days = [baseline['daily'].get(first + timedelta(i)) for i in range(size)]
        points.append({
            'start': first.isoformat(), 'end': min(first + timedelta(size - 1), last).isoformat(),
            'amount': sum(d['amount'] for d in days if d), 'count': sum(d['count'] for d in days if d),
        })
    return {'unit': 'day' if size == 1 else 'week', 'points': points}


def substitute_defaults(categories):
    """고른 카테고리의 대체 비용 기본값 (화면의 선택지 설명에 씀). 정한 값이 없는 카테고리는 빠짐"""
    return [{'category': c.name, 'label': SUBSTITUTES[c.code][0], 'unit_cost': SUBSTITUTES[c.code][1]}
            for c in categories if c.code in SUBSTITUTES]


# ------------------------------------------------------------------ 절약 방법 비교
COMPARE_RATIO = Fraction(7, 10)  # 금액 규칙은 평소(중앙값)보다 30% 낮춘 값을 제안
MAX_COMPARE = 4


def compare_values(baseline):
    """비교할 (rule_type, value) 목록. 결제 1건 상한 → 횟수 → 하루 지출 순서

    횟수는 하루 1회와 '지금 가장 많은 날보다 1회 적게'를 봄. 0회(아예 안 쓰기)는 제안하지 않고 직접 고르게 둠
    """
    if baseline['source'] == 'quick':
        price, daily = baseline['unit_price'], baseline['unit_price'] * baseline['daily_count']
    else:
        price = median(baseline['payments'])
        daily = median(d['amount'] for d in baseline['daily'].values())
    top_count = _peaks(baseline)[1]
    counts = [n for n in dict.fromkeys((top_count - 1, 1)) if 1 <= n < top_count]
    return [
        (MAX_UNIT_PRICE, floor(Fraction(price) * COMPARE_RATIO) // 100 * 100),
        *((MAX_COUNT, n) for n in counts),
        (MAX_DAILY_AMOUNT, floor(Fraction(daily) * COMPARE_RATIO) // 100 * 100),
    ]


def compare_rules(baseline, user=None, substitute_options=None):
    """같은 기준 데이터로 여러 절약 방법을 simulate 로 계산. 절약되지 않는 방법은 뺌 (최대 MAX_COMPARE 개)"""
    ranges = rule_ranges(baseline, user)
    if not any(r['available'] for r in ranges.values()):
        return []
    results = [simulate(baseline, rule_type, value, substitute_options)
               for rule_type, value in compare_values(baseline)
               if value > 0 and _in_range(ranges, rule_type, value) and not rule_value_error(rule_type, value)]
    return [r for r in results if r['saving'] > 0][:MAX_COMPARE]


# ------------------------------------------------------------------ Agent 후보 (패턴 → 규칙 후보)
CANDIDATE_RATIO = Fraction(7, 10)   # 지금보다 30% 낮춘 값을 목표로
MIN_CANDIDATE_PRICE = 1000          # 결제 1건 상한 후보가 이보다 낮으면 버림
MIN_CANDIDATE_DAILY = 1000
MAX_CANDIDATE_CATEGORIES = 3


def candidate_values(pattern):
    """카테고리 패턴 하나 → [(rule_type, value)] (중복 없이, 결정적 규칙)"""
    values = []
    price = floor(pattern['median_unit'] * CANDIDATE_RATIO) // 100 * 100
    if price >= MIN_CANDIDATE_PRICE:
        values.append((MAX_UNIT_PRICE, price))
    # 횟수 규칙은 하루 1회 이상 남김 (0회 = 기간 내내 끊기는 절약액이 100%라 추천 후보에서 뺌, 시뮬레이션에서는 고를 수 있음)
    per_day = pattern['daily_count']
    counts = [floor(per_day) - 1, 1] if per_day >= 1.5 else [1]
    for count in dict.fromkeys(c for c in counts if c >= 1):
        values.append((MAX_COUNT, count))
    daily = floor(pattern['median_daily_amount'] * CANDIDATE_RATIO) // 1000 * 1000
    if daily >= MIN_CANDIDATE_DAILY:
        values.append((MAX_DAILY_AMOUNT, daily))
    return values


def _in_range(ranges, rule_type, value):
    r = ranges[rule_type]
    return r['available'] and r['min'] <= value <= r['max'] and not (value - r['min']) % r['step']


def build_candidates(user, start, end, patterns):
    """패턴의 개선 여지 카테고리마다 규칙 후보를 만들고 예상 절약액을 계산합니다.

    범위를 벗어나거나 절약액이 0 이하인 후보는 버립니다. 절약액이 큰 순서로 돌려줍니다.
    """
    by_code = {c['code']: c for c in patterns['categories']}
    categories = Category.objects.in_bulk([by_code[code]['category'] for code in patterns['focus']])
    candidates = []
    for code in patterns['focus']:
        pattern = by_code[code]
        category = categories[pattern['category']]
        baseline = ledger_baseline(user, [category], start, end)
        ranges = rule_ranges(baseline, user)
        for rule_type, value in candidate_values(pattern):
            if not _in_range(ranges, rule_type, value) or rule_value_error(rule_type, value):
                continue
            result = simulate(baseline, rule_type, value)
            if result['saving'] <= 0:
                continue
            candidates.append({
                'id': f'{code}:{rule_type}:{value}',
                'category': {'id': category.id, 'code': code, 'name': category.name},
                **result,
            })
    candidates.sort(key=lambda c: (-c['saving'], c['id']))
    return candidates
