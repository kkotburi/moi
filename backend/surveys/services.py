"""소비 MBTI 판단.

1) 간이 검사: 문항 답(1~4)을 축별 점수로 바꿔 유형 코드를 만듭니다.
2) 가계부 AI 분석: 기간 요약을 ai-proxy 에 보내 유형 코드를 받습니다.
"""
from rest_framework.exceptions import APIException, ValidationError

from common.ai import AIUnavailable, call_ai
from ledger.services import summarize

from .models import SpendingType, SurveyAxis, SurveyQuestion

ANSWER_MIN, ANSWER_MAX = 1, 4


class ServiceUnavailable(APIException):
    status_code = 503
    default_detail = 'AI 서버에 연결할 수 없어요. 잠시 후 다시 시도해 주세요.'


def score_answers(answers):
    """answers: {"문항 id": 1~4} → (유형 코드, 글자별 점수)"""
    questions = list(SurveyQuestion.objects.select_related('axis'))
    if not questions:
        raise ValidationError({'detail': '검사 문항이 아직 준비되지 않았어요.'})
    if not isinstance(answers, dict):
        raise ValidationError({'answers': '{"문항 id": 1~4} 형식으로 보내 주세요.'})

    axes = list(SurveyAxis.objects.all())
    scores = {}
    for axis in axes:
        scores[axis.left_letter] = 0
        scores[axis.right_letter] = 0

    leaning = {}   # 축 id → 그 축 첫 문항(번호가 가장 앞)에서 기운 글자. 점수가 같을 때 씀
    for question in questions:   # order 순
        value = answers.get(str(question.id))
        if not isinstance(value, int) or not ANSWER_MIN <= value <= ANSWER_MAX:
            raise ValidationError({'answers': f'{question.order}번 문항에 1~4로 답해 주세요.'})
        axis = question.axis
        other = axis.right_letter if question.agree_letter == axis.left_letter else axis.left_letter
        scores[question.agree_letter] += value - ANSWER_MIN   # '그렇다'일수록 agree 쪽
        scores[other] += ANSWER_MAX - value                   # '아니다'일수록 반대쪽
        if axis.id not in leaning:
            agreed = value > (ANSWER_MIN + ANSWER_MAX) / 2    # 1~4에는 가운데가 없어 늘 한쪽으로 기움
            leaning[axis.id] = question.agree_letter if agreed else other

    def pick(axis):
        left, right = scores[axis.left_letter], scores[axis.right_letter]
        if left != right:
            return axis.left_letter if left > right else axis.right_letter
        # 같은 점수: 축의 문항 수가 짝수일 때만 생김 (지금은 5개라 안 생김). 축의 첫 문항 답으로 정함
        return leaning.get(axis.id, axis.left_letter)

    code = ''.join(pick(axis) for axis in axes)
    return code, scores


def find_type(code):
    try:
        return SpendingType.objects.get(code=code)
    except SpendingType.DoesNotExist:
        raise ValidationError({'detail': f'{code} 유형이 아직 등록되지 않았어요.'})


def analyze_ledger(user, start, end):
    """가계부 기간 요약으로 AI가 유형을 고릅니다. → (SpendingType, 이유, 보낸 요약)"""
    summary = summarize(user, start, end)
    if summary['count'] == 0:
        raise ValidationError({'detail': '이 기간에 가계부 기록이 없어요.'})
    types = list(SpendingType.objects.values('code', 'name', 'summary'))
    if not types:
        raise ValidationError({'detail': '소비 유형이 아직 준비되지 않았어요.'})

    # 개인정보(메모, 아이디 등)는 보내지 않고 집계된 숫자만 보냅니다.
    payload = {
        'summary': {
            'days': summary['days'],
            'total': summary['total'],
            'count': summary['count'],
            'planned_amount': summary['planned_amount'],
            'impulse_amount': summary['impulse_amount'],
            'by_category': [
                {'name': c['name'], 'amount': c['amount'], 'count': c['count'], 'ratio': c['ratio']}
                for c in summary['by_category']
            ],
        },
        'axes': list(SurveyAxis.objects.values('name', 'left_letter', 'left_label', 'right_letter', 'right_label')),
        'types': types,
    }
    try:
        result = call_ai('/mbti', payload)
    except AIUnavailable:
        raise ServiceUnavailable()

    code = str(result.get('code', '')).upper()
    spending_type = SpendingType.objects.filter(code=code).first()
    if spending_type is None:
        raise ServiceUnavailable('AI가 알 수 없는 유형을 돌려줬어요. 다시 시도해 주세요.')
    return spending_type, str(result.get('reason', '')), summary
