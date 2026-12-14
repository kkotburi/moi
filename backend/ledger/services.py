"""가계부 집계. 분석·MBTI AI 분석·시뮬레이션·추천이 모두 이 함수를 씁니다."""
from django.db.models import Count, Sum

from .models import Category, Expense


def summarize(user, start, end):
    """기간(start~end) 동안의 총지출과 카테고리별 금액·비율."""
    qs = Expense.objects.filter(user=user, spent_on__range=(start, end))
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
        'days': (end - start).days + 1,
        'total': total,
        'count': qs.count(),
        'planned_amount': planned,
        'impulse_amount': total - planned,
        'by_category': by_category,
    }


def daily_totals(user, start, end):
    rows = (
        Expense.objects.filter(user=user, spent_on__range=(start, end))
        .values('spent_on').annotate(amount=Sum('amount')).order_by('spent_on')
    )
    return [{'date': row['spent_on'].isoformat(), 'amount': row['amount']} for row in rows]
