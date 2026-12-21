"""챌린지 추천 Agent 가 고른 도구를 실행합니다. (추천 흐름은 recommend.py)"""
import json
import logging

from .tools import TOOLS, ToolError

logger = logging.getLogger(__name__)

MAX_CALLS_PER_STEP = 4   # 한 단계에서 동시에 부를 수 있는 도구 수
MAX_TOOL_RESULT = 2500   # 도구 결과 글자 수 (AI 에 다시 보내므로 토큰과 직결)


class Context:
    """한 번의 추천 동안 도구가 함께 쓰는 값 (토큰 사용량)"""

    def __init__(self):
        self.usage = {'prompt_tokens': 0, 'completion_tokens': 0, 'total_tokens': 0, 'ai_calls': 0,
                      'embed_tokens': 0}

    def add_usage(self, usage):
        self.usage['ai_calls'] += 1
        for key in ('prompt_tokens', 'completion_tokens', 'total_tokens'):
            self.usage[key] += int((usage or {}).get(key, 0))


def run_tool(user, ctx, name, arguments):
    spec = TOOLS.get(name)
    if spec is None:
        return {'error': f'{name} 도구는 없어요.'}
    try:
        args = json.loads(arguments or '{}')
        if not isinstance(args, dict):
            raise ValueError
    except ValueError:
        return {'error': '도구 인자가 JSON 객체가 아니에요.'}
    allowed = set(spec['parameters'])
    args = {key: value for key, value in args.items() if key in allowed}
    try:
        return spec['fn'](user, ctx, **args)
    except ToolError as exc:
        return {'error': str(exc)}
    except TypeError:
        return {'error': f"필요한 값이 빠졌어요: {', '.join(spec['required'])}"}
    except Exception:  # 도구 하나가 실패해도 추천은 이어가도록
        logger.exception('coach tool %s failed', name)
        return {'error': '이 데이터를 불러오지 못했어요.'}
