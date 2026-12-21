"""챌린지 일일 기록: 기록할 수 있는 날짜와 달성 현황 (화면과 서버가 같은 규칙을 씀)

- 기록 가능 기간: max(시작일, 가입일) ~ min(종료일, 오늘)
- 진행률: 성공 일수 ÷ 참여자별 기록 가능 전체 일수 (max(시작일, 가입일) ~ 종료일)
- 미기록: 기록 가능 시작일 ~ min(오늘, 종료일) 중 기록이 없는 날

성공 판정 (judge)
- 규칙 챌린지: 그날 값이 목표값 이하이면 성공
- 직접 만든 챌린지(목표 금액·횟수): 기준 안에서 그날까지 더한 값이 목표 이하이면 성공
  기준은 하루 / 일주일(시작일부터 7일씩) / 기간 전체. 목표 금액은 항상 기간 전체
"""
from collections import defaultdict

from django.utils import timezone
from rest_framework.exceptions import ValidationError

from ledger.models import Expense

from . import rules
from .models import ChallengeLog

DAY, WEEK, TOTAL = 'day', 'week', 'total'


def goal(challenge):
    """캘린더가 보는 목표 {type: 하루에 적는 값의 종류, value: 상한, span: 더하는 기준}. 목표가 없으면 None"""
    if challenge.rule_type:
        return {'type': challenge.rule_type, 'value': challenge.rule_value, 'span': DAY}
    if challenge.target_count is not None:
        return {'type': rules.MAX_COUNT, 'value': challenge.target_count, 'span': challenge.target_count_unit or TOTAL}
    if challenge.target_amount:
        return {'type': rules.MAX_DAILY_AMOUNT, 'value': challenge.target_amount, 'span': TOTAL}
    return None


def block(challenge, span, day):
    """같은 묶음의 날짜끼리 값을 더함"""
    if span == DAY:
        return day
    return (day - challenge.start_on).days // 7 if span == WEEK else 0


def judge(challenge, logs):
    """기록마다 성공인지 → {날짜: bool}"""
    target = goal(challenge)
    used, result = defaultdict(int), {}
    for log in sorted(logs, key=lambda item: item.date):
        key = block(challenge, target['span'], log.date)
        used[key] += log.value
        result[log.date] = used[key] <= target['value']
    return result


def usage(challenge, logs, day):
    """day 가 속한 묶음(이번 주·기간 전체)에서 지금까지 쓴 값. 하루 기준이면 None"""
    target = goal(challenge)
    if target['span'] == DAY:
        return None
    key = block(challenge, target['span'], day)
    used = sum(log.value for log in logs if block(challenge, target['span'], log.date) == key)
    return {'span': target['span'], 'used': used, 'limit': target['value']}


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
    results = judge(challenge, logs)
    success = sum(1 for log in in_window if results[log.date])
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
        'usage': usage(challenge, logs, max(last, challenge.start_on)),
    }


def user_logs(challenge, user):
    return list(ChallengeLog.objects.filter(challenge=challenge, user=user).select_related('challenge'))


def ledger_value(challenge, user, day):
    """그날 챌린지 카테고리 가계부로 계산한 기록 제안값 (저장하지 않음, 사용자가 확인 후 저장)

    결제 1건 상한 → 그날 가장 비싼 결제, 횟수 → 결제 건수, 지출 금액 → 합계. 결제가 없으면 0.
    """
    target = goal(challenge)
    expenses = Expense.objects.filter(user=user, spent_on=day)
    if challenge.category_id:  # 예전 '전체' 챌린지는 모든 카테고리
        expenses = expenses.filter(category_id=challenge.category_id)
    rows = list(expenses.order_by('-amount', 'id').values('title', 'amount'))
    amounts = [r['amount'] for r in rows]
    if target['type'] == rules.MAX_UNIT_PRICE:
        value = max(amounts, default=0)
    elif target['type'] == rules.MAX_COUNT:
        value = len(amounts)
    else:
        value = sum(amounts)
    others = [log for log in user_logs(challenge, user) if log.date != day]
    results = judge(challenge, [*others, ChallengeLog(challenge=challenge, user=user, date=day, value=value)])
    return {
        'date': day.isoformat(), 'value': value, 'count': len(rows), 'total': sum(amounts),
        'success': results[day],
        'expenses': rows[:10],
        'basis': f"{challenge.category.name if challenge.category else '전체'} 가계부 {len(rows)}건 기준",
    }
