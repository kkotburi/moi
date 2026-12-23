"""쿼리 파라미터의 숫자 확인"""
from rest_framework.exceptions import ValidationError


def int_param(params, name):
    """비어 있으면 None, 숫자가 아니면 500 대신 400"""
    raw = params.get(name)
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        raise ValidationError({name: '숫자로 보내 주세요.'})
