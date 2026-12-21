"""기간(start ~ end) 쿼리 파라미터 처리. 가계부·분석·시뮬레이션이 같이 씁니다."""
from datetime import date

from django.utils import timezone
from rest_framework.exceptions import ValidationError

MAX_PERIOD_DAYS = 366


def parse_date(value, name):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValidationError({name: '날짜는 YYYY-MM-DD 형식으로 보내 주세요.'})


def parse_period(params, required=False):
    """params 에서 start, end 를 읽습니다.

    값이 없으면 이번 달 1일 ~ 오늘을 씁니다. (required=True 면 400)
    """
    today = timezone.localdate()
    start_raw, end_raw = params.get('start'), params.get('end')
    if required and (not start_raw or not end_raw):
        raise ValidationError({'detail': '기간(start, end)을 지정해 주세요.'})
    start = parse_date(start_raw, 'start') if start_raw else today.replace(day=1)
    end = parse_date(end_raw, 'end') if end_raw else today
    if start > end:
        raise ValidationError({'detail': '시작일이 종료일보다 늦어요.'})
    if (end - start).days + 1 > MAX_PERIOD_DAYS:
        raise ValidationError({'detail': f'기간은 최대 {MAX_PERIOD_DAYS}일까지 지정할 수 있어요.'})
    return start, end


def passed_days(start, end):
    """합계에 들어가는 날수. 종료일이 미래면 오늘까지만 셈 (기간 전체가 미래면 기간 그대로)"""
    today = timezone.localdate()
    return ((min(end, today) if start <= today else end) - start).days + 1
