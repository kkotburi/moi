"""절약 시뮬레이션 계산.

- 기준: 지난 기간(start~end)의 실제 가계부 지출
- 사용자가 카테고리별 '목표 금액'을 정하면 (가격 기준, 횟수 아님)
- 그 기간에 아낄 수 있었던 금액과, 30일·1년으로 환산한 금액을 돌려줍니다.
"""
from rest_framework.exceptions import ValidationError

from ledger.models import Category
from ledger.services import summarize

DAYS_PER_MONTH = 30
DAYS_PER_YEAR = 365


def total_saving(items):
    """'전체' 항목(category None)이 있으면 그 값이 총 절약액, 없으면 카테고리 항목의 합"""
    overall = next((i for i in items if i['category'] is None), None)
    return overall['saving'] if overall else sum(i['saving'] for i in items)


def calculate(user, start, end, items):
    """items: [{"category": id 또는 None, "target_amount": 정수}, ...]"""
    if not items:
        raise ValidationError({'items': '목표를 하나 이상 정해 주세요.'})
    summary = summarize(user, start, end)
    past_by_category = {row['category']: row['amount'] for row in summary['by_category']}
    names = dict(Category.objects.values_list('id', 'name'))

    seen = set()
    results = []
    for item in items:
        category = item.get('category')
        if category in seen:
            raise ValidationError({'items': '같은 카테고리를 두 번 넣었어요.'})
        seen.add(category)
        if category is not None and category not in names:
            raise ValidationError({'items': f'{category}번 카테고리가 없어요.'})
        past = summary['total'] if category is None else past_by_category.get(category, 0)
        target = item['target_amount']
        saving = past - target
        results.append({
            'category': category,
            'category_name': '전체' if category is None else names[category],
            'past_amount': past,
            'target_amount': target,
            'saving': saving,
            'saving_rate': round(saving / past, 4) if past else 0,
        })

    days = summary['days']
    period_saving = total_saving(results)
    return {
        'start': summary['start'],
        'end': summary['end'],
        'days': days,
        'past_total': summary['total'],
        'items': results,
        'period_saving': period_saving,
        'monthly_saving': round(period_saving * DAYS_PER_MONTH / days),
        'yearly_saving': round(period_saving * DAYS_PER_YEAR / days),
    }
