"""챌린지 일일 기록: 기록할 수 있는 날짜와 달성 현황 (화면과 서버가 같은 규칙을 씀)

- 기록 가능 기간: max(시작일, 가입일) ~ min(종료일, 오늘)
- 진행률: 성공 일수 ÷ 참여자별 기록 가능 전체 일수 (max(시작일, 가입일) ~ 종료일)
- 미기록: 기록 가능 시작일 ~ min(오늘, 종료일) 중 기록이 없는 날
"""
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from ledger.models import Expense

from .models import ChallengeLog


def first_day(challenge, membership):
    return max(challenge.start_on, timezone.localdate(membership.joined_at))


def window(challenge, membership):
    """(기록 가능 첫날, 기록 가능 마지막 날). 아직 기록할 수 있는 날이 없으면 마지막 날이 첫날보다 이릅니다."""
    return first_day(challenge, membership), min(challenge.end_on, timezone.localdate())


def check_date(challenge, membership, day):
    first, last = window(challenge, membership)
    if day > timezone.localdate():
        raise ValidationError({'date': '미래 날짜는 기록할 수 없어요.'})
    if not first <= day <= last:
        if day < challenge.start_on or day > challenge.end_on:
            raise ValidationError({'date': f'챌린지 기간({challenge.start_on} ~ {challenge.end_on}) 안의 날짜만 기록할 수 있어요.'})
        raise ValidationError({'date': f'참여한 날({first})부터 기록할 수 있어요.'})


def summary(challenge, membership, logs):
    first, last = window(challenge, membership)
    total = max(0, (challenge.end_on - first).days + 1)
    elapsed = max(0, (last - first).days + 1)
    in_window = [log for log in logs if first <= log.date <= last]
    success = sum(1 for log in in_window if log.value <= challenge.rule_value)
    failed = len(in_window) - success
    return {
        'first_day': first.isoformat(),
        'last_day': last.isoformat() if elapsed else None,
        'total_days': total,
        'challenge_days': challenge.duration_days,
        'success_days': success,
        'failed_days': failed,
        'missing_days': elapsed - len(in_window),
        'progress': round(success / total, 4) if total else 0,
    }


def user_logs(challenge, user):
    return list(ChallengeLog.objects.filter(challenge=challenge, user=user).select_related('challenge'))


def ledger_value(challenge, user, day):
    """그날 챌린지 카테고리 가계부로 계산한 기록 제안값 (저장하지 않음, 사용자가 확인 후 저장)

    결제 1건 상한 → 그날 가장 비싼 결제, 횟수 상한 → 결제 건수, 하루 지출 상한 → 합계. 결제가 없으면 0.
    """
    rows = list(Expense.objects.filter(user=user, category_id=challenge.category_id, spent_on=day)
                .order_by('-amount', 'id').values('title', 'amount'))
    amounts = [r['amount'] for r in rows]
    if challenge.rule_type == 'max_unit_price':
        value = max(amounts, default=0)
    elif challenge.rule_type == 'max_count':
        value = len(amounts)
    else:
        value = sum(amounts)
    return {
        'date': day.isoformat(), 'value': value, 'count': len(rows), 'total': sum(amounts),
        'success': value <= challenge.rule_value,
        'expenses': rows[:10],
        'basis': f'{challenge.category.name} 가계부 {len(rows)}건 기준',
    }
