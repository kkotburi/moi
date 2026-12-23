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


# 축 판단에 쓰는 카테고리 묶음 (생필품·교통·통신·구독·교육·기타는 필수 지출이라 빼고 봄)
EXPERIENCE_CODES = {'eating_out', 'delivery', 'cafe', 'culture'}   # 경험(X)
GOODS_CODES = {'shopping'}                                         # 소유(O)
SATISFACTION_CODES = {'cafe', 'shopping', 'culture'}               # 가심비(E): 꼭 필요하진 않지만 기분·만족을 위한 지출


def ledger_indicators(summary):
    """축 판단에 쓰는 비율 (0~1). 같은 가계부면 늘 같은 값"""
    total = summary['total'] or 0
    rate = lambda value: round(value / total, 4) if total else 0
    share = lambda codes: rate(sum(c['amount'] for c in summary['by_category'] if c.get('code') in codes))
    return {
        'impulse_rate': rate(summary['impulse_amount']),
        'experience_rate': share(EXPERIENCE_CODES),
        'goods_rate': share(GOODS_CODES),
        'satisfaction_rate': share(SATISFACTION_CODES),
    }


def _lean_pi(ind):
    if ind['impulse_rate'] >= 0.35:
        return 'I'
    if ind['impulse_rate'] <= 0.2:
        return 'P'
    return None


def _lean_ve(ind):
    if ind['satisfaction_rate'] >= 0.3:
        return 'E'
    if ind['satisfaction_rate'] <= 0.15:
        return 'V'
    return None


def _lean_xo(ind):
    exp, goods = ind['experience_rate'], ind['goods_rate']
    if exp >= 0.2 and exp >= goods * 2:
        return 'X'
    if goods >= 0.1 and goods >= exp:
        return 'O'
    return None


# 축(왼쪽 글자, 오른쪽 글자) → 지표가 뚜렷하면 그 글자, 애매하면 None
AXIS_RULES = {('P', 'I'): _lean_pi, ('V', 'E'): _lean_ve, ('X', 'O'): _lean_xo}


def decide_letters(axes, indicators, previous):
    """축마다 정해진 글자 (뚜렷하면 지표로, 애매하면 지난 AI 결과의 글자로). 둘 다 없으면 None = AI 가 고름

    같은 숫자에 AI 가 다른 답을 내는 일이 있어서(12/22 점검: 거의 같은 가계부로 IVX → IEX),
    정할 수 있는 축은 서버가 정하고 AI 는 처음 분석하는 애매한 축만 고르게 함
    """
    letters = []
    for i, axis in enumerate(axes):
        rule = AXIS_RULES.get((axis['left_letter'], axis['right_letter']))
        letter = rule(indicators) if rule else None
        if letter is None and previous and len(previous) == len(axes):
            letter = previous[i]
        letters.append(letter)
    return letters


def previous_ledger_code(user):
    from .models import SurveyResult
    last = (SurveyResult.objects.filter(user=user, source=SurveyResult.SOURCE_LEDGER_AI)
            .select_related('spending_type').first())
    return last.spending_type.code if last else None


def analyze_ledger(user, start, end):
    """가계부 기간 요약으로 AI가 유형을 고릅니다. → (SpendingType, 이유, 보낸 요약)"""
    summary = summarize(user, start, end)
    if summary['count'] == 0:
        raise ValidationError({'detail': '이 기간에 가계부 기록이 없어요.'})
    types = list(SpendingType.objects.values('code', 'name', 'summary'))
    if not types:
        raise ValidationError({'detail': '소비 유형이 아직 준비되지 않았어요.'})

    # 개인정보(메모, 아이디 등)는 보내지 않고 집계된 숫자만 보냅니다.
    axes = list(SurveyAxis.objects.order_by('order').values('name', 'left_letter', 'left_label', 'right_letter', 'right_label'))
    indicators = ledger_indicators(summary)
    previous = previous_ledger_code(user)
    letters = decide_letters(axes, indicators, previous)
    payload = {
        'indicators': indicators,
        'previous': previous,
        # 서버가 정한 축 글자 (null 인 축만 AI 가 고름). 이유 문장이 최종 유형과 어긋나지 않게 미리 알려 줌
        'fixed': {axis['name']: letter for axis, letter in zip(axes, letters) if letter},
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
        'axes': axes,
        'types': types,
    }
    try:
        result = call_ai('/mbti', payload)
    except AIUnavailable:
        raise ServiceUnavailable()

    code = str(result.get('code', '')).upper()
    if len(code) == len(letters):
        code = ''.join(fixed or ai for fixed, ai in zip(letters, code))  # AI 가 정해진 글자를 어겨도 서버 기준으로
    spending_type = SpendingType.objects.filter(code=code).first()
    if spending_type is None:
        raise ServiceUnavailable('AI가 알 수 없는 유형을 돌려줬어요. 다시 시도해 주세요.')
    return spending_type, str(result.get('reason', '')), summary
