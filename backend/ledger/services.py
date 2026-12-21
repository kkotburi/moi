"""가계부 집계. 분석·MBTI AI 분석·시뮬레이션·추천이 모두 이 함수를 씁니다.

합계는 오늘까지의 지출만 더합니다. 미리 적어 둔 미래 지출은 그 날짜가 되면 들어갑니다.
"""
from django.db.models import Count, Max, Sum
from django.utils import timezone

from common.period import passed_days

from .models import Category, Expense


def summarize(user, start, end):
    """기간(start~end) 동안의 총지출과 카테고리별 금액·비율."""
    qs = Expense.objects.counted(user, start, end)
    total = qs.aggregate(total=Sum('amount'))['total'] or 0
    rows = (
        qs.values('category')
        .annotate(amount=Sum('amount'), count=Count('id'))
        .order_by('-amount')
    )
    categories = Category.objects.in_bulk([row['category'] for row in rows])
    by_category = []
    for row in rows:
        category = categories[row['category']]
        by_category.append({
            'category': category.id,
            'code': category.code,
            'name': category.name,
            'color': category.color,
            'amount': row['amount'],
            'count': row['count'],
            'ratio': round(row['amount'] / total, 4) if total else 0,
        })
    planned = qs.filter(is_planned=True).aggregate(s=Sum('amount'))['s'] or 0
    return {
        'start': start.isoformat(),
        'end': end.isoformat(),
        'days': passed_days(start, end),
        'total': total,
        'count': qs.count(),
        'planned_amount': planned,
        'impulse_amount': total - planned,
        'by_category': by_category,
    }


def daily_totals(user, start, end):
    rows = (
        Expense.objects.counted(user, start, end)
        .values('spent_on').annotate(amount=Sum('amount')).order_by('spent_on')
    )
    return [{'date': row['spent_on'].isoformat(), 'amount': row['amount']} for row in rows]


def upcoming(user):
    """미리 적어 둔 예정 지출 (내일부터). 합계에는 아직 들어가지 않습니다."""
    row = Expense.objects.filter(user=user, spent_on__gt=timezone.localdate()).aggregate(
        amount=Sum('amount'), count=Count('id'), last=Max('spent_on'))
    return {'count': row['count'], 'amount': row['amount'] or 0,
            'last_date': row['last'].isoformat() if row['last'] else None}
