"""소비 패턴 지표 (규칙 코드). AI 추천 Agent 와 화면이 같이 씁니다.

카테고리마다 금액·비중, 결제 빈도, 결제 단가, 하루 지출, 충동 비율, 요일 집중, 직전 기간 대비 변화를 계산하고,
정해진 규칙으로 '줄일 여지가 큰 카테고리'를 최대 3개 고릅니다. AI 는 이 결과를 설명만 합니다.
"""
from collections import defaultdict
from datetime import timedelta
from statistics import median

from common.period import passed_days

from .models import Category, Expense

# 고정비 성격: 매달 정해진 돈이 나가 결제 습관으로는 줄지 않음 → 줄이기 추천·습관 챌린지 대상에서 뺌.
# 사용자가 가계부에서 직접 고를 수 있고(User.fixed_cost_codes), 고르기 전에는 이 기본값을 씀
DEFAULT_FIXED_COST_CODES = frozenset({'housing', 'telecom', 'subscription', 'education'})
# 줄이지 않는 지출: 아끼라고 하면 안 되는 카테고리 (의료·병원). 고정비 설정과 상관없이 늘 줄이기 대상에서 뺌
ESSENTIAL_CODES = frozenset({'medical'})
MIN_RECORDS = 10   # 이보다 적으면 패턴을 말하기 어려움
TOP_FOR_FOCUS = 5  # 금액 상위 몇 개 안에서 고를지
MAX_FOCUS = 3
WEEKDAYS = '월화수목금토일'


def fixed_cost_codes(user):
    """이 사용자가 고정비로 보는 카테고리 code 집합 (로그인 안 했거나 아직 안 골랐으면 기본값)"""
    codes = getattr(user, 'fixed_cost_codes', None)
    return DEFAULT_FIXED_COST_CODES if codes is None else frozenset(codes)


def _rate(part, whole):
    return round(part / whole, 4) if whole else 0


def analyze(user, start, end):
    days = passed_days(start, end)  # 미래의 예정 지출은 합계에 넣지 않음
    rows = list(Expense.objects.counted(user, start, end)
                .values_list('category_id', 'spent_on', 'amount', 'is_planned'))
    prev_end = start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=days - 1)
    previous = defaultdict(int)
    for category_id, amount in Expense.objects.counted(
            user, prev_start, prev_end).values_list('category_id', 'amount'):
        previous[category_id] += amount

    total = sum(r[2] for r in rows)
    by_category = defaultdict(list)
    for row in rows:
        by_category[row[0]].append(row)
    names = Category.objects.in_bulk(by_category.keys())
    fixed_codes = fixed_cost_codes(user)

    categories = []
    for category_id, items in by_category.items():
        category = names[category_id]
        amounts = [r[2] for r in items]
        amount = sum(amounts)
        daily = defaultdict(int)
        weekday = defaultdict(int)
        for _c, day, value, _p in items:
            daily[day] += value
            weekday[day.weekday()] += value
        top_day, top_day_amount = max(weekday.items(), key=lambda kv: kv[1])
        impulse = sum(r[2] for r in items if not r[3])
        prev = previous.get(category_id, 0)
        categories.append({
            'category': category.id, 'code': category.code, 'name': category.name,
            'amount': amount, 'share': _rate(amount, total),
            'count': len(items), 'daily_count': round(len(items) / days, 2), 'active_days': len(daily),
            'avg_unit': round(amount / len(items)), 'median_unit': round(median(amounts)), 'max_unit': max(amounts),
            'avg_daily_amount': round(amount / len(daily)), 'median_daily_amount': round(median(daily.values())),
            'max_daily_amount': max(daily.values()),
            'impulse_rate': _rate(impulse, amount),
            'top_weekday': WEEKDAYS[top_day], 'top_weekday_share': _rate(top_day_amount, amount),
            'previous_amount': prev,
            'change_rate': round(amount / prev - 1, 4) if prev else None,
            'fixed_cost': category.code in fixed_codes,
            'essential': category.code in ESSENTIAL_CODES,
        })
    categories.sort(key=lambda c: -c['amount'])

    candidates = [c for c in categories[:TOP_FOR_FOCUS] if not c['fixed_cost'] and not c['essential']]
    candidates.sort(key=lambda c: (c['share'], c['change_rate'] or 0, c['impulse_rate']), reverse=True)
    impulse_total = sum(r[2] for r in rows if not r[3])
    return {
        'start': start.isoformat(), 'end': end.isoformat(), 'days': days,
        'total': total, 'count': len(rows), 'impulse_rate': _rate(impulse_total, total),
        'previous_start': prev_start.isoformat(), 'previous_end': prev_end.isoformat(),
        'previous_total': sum(previous.values()),
        'enough': len(rows) >= MIN_RECORDS, 'min_records': MIN_RECORDS,
        'categories': categories,
        'focus': [c['code'] for c in candidates[:MAX_FOCUS]],
    }
