"""모이 AI Proxy (FastAPI)

Django 만 서버 안(127.0.0.1)에서 이 서버를 부릅니다. AI 키는 여기 .env 에만 둡니다.
- POST /mbti       가계부 기간 요약 → 소비 MBTI 유형 코드와 이유
- POST /relevance  챌린지 정보 + 모임 글 → 관련 있는지와 이유
- POST /chat       챌린지 추천 Agent의 한 단계: 대화 + 도구 목록 → 답 또는 도구 호출 요청
- POST /embed      RAG 검색용 문장 임베딩
- GET  /health     살아 있는지 확인

/chat 은 도구를 직접 실행하지 않습니다. 도구는 DB가 있는 Django 가 실행하고, 여기는 키를 들고 AI만 부릅니다.

AI 응답 형식이 깨지면 502 를 돌려주고, Django 쪽에서 '판단 보류' 등으로 처리합니다.
"""
import json
import os
from typing import Any

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

load_dotenv()

AI_API_KEY = os.getenv('AI_API_KEY', '')
AI_BASE_URL = os.getenv('AI_BASE_URL', 'https://gms.ssafy.io/gmsapi/api.openai.com/v1').rstrip('/')
AI_MODEL = os.getenv('AI_MODEL', 'gpt-5.4-nano')
AI_TIMEOUT = float(os.getenv('AI_TIMEOUT', '12'))
AI_EMBED_MODEL = os.getenv('AI_EMBED_MODEL', 'text-embedding-3-small')
MAX_CHAT_MESSAGES = 40
MAX_EMBED_TEXTS = 100

app = FastAPI(title='moi ai-proxy')


# ------------------------------------------------------------------ 요청 형식
class MbtiRequest(BaseModel):
    summary: dict[str, Any]
    axes: list[dict[str, Any]]
    types: list[dict[str, Any]]
    indicators: dict[str, Any] = {}
    previous: str | None = None
    fixed: dict[str, str] = {}   # 서버가 지표로 정한 축 글자 (축 이름 → 글자)


class RelevanceRequest(BaseModel):
    challenge: dict[str, Any]
    post: dict[str, Any]


class ChatRequest(BaseModel):
    messages: list[dict[str, Any]]
    tools: list[dict[str, Any]] = []
    tool_choice: str = 'auto'


class EmbedRequest(BaseModel):
    texts: list[str]


# ------------------------------------------------------------------ AI 호출
async def post_ai(path: str, body: dict) -> dict:
    """GMS(OpenAI 호환) 주소를 부릅니다. 실패하면 502."""
    if not AI_API_KEY:
        raise HTTPException(status_code=503, detail='AI_API_KEY 가 설정되지 않았어요.')
    try:
        async with httpx.AsyncClient(timeout=AI_TIMEOUT) as client:
            response = await client.post(
                f'{AI_BASE_URL}{path}', headers={'Authorization': f'Bearer {AI_API_KEY}'}, json=body,
            )
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f'AI 응답을 받지 못했어요: {exc.__class__.__name__}')


async def ask_json(system: str, user: str) -> dict:
    """채팅 완성 API 를 불러 JSON 객체 하나를 받습니다."""
    data = await post_ai('/chat/completions', {
        'model': AI_MODEL,
        'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}],
        'response_format': {'type': 'json_object'},
    })
    try:
        return json.loads(data['choices'][0]['message']['content'])
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f'AI 응답 형식이 올바르지 않아요: {exc.__class__.__name__}')


def usage_of(data: dict) -> dict:
    usage = data.get('usage') or {}
    return {key: int(usage.get(key) or 0) for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')}


# ------------------------------------------------------------------ API
@app.get('/health')
def health():
    return {'status': 'ok', 'model': AI_MODEL, 'key_configured': bool(AI_API_KEY)}


@app.post('/mbti')
async def mbti(req: MbtiRequest):
    codes = [t['code'] for t in req.types]
    system = (
        '너는 소비 습관을 분석하는 도우미다. 사용자의 가계부 요약을 보고 주어진 소비 유형 중 하나를 고른다. '
        '반드시 {"code": "유형 코드", "reason": "한국어 두세 문장 이유"} 형식의 JSON 으로만 답한다. '
        f'code 는 다음 중 하나여야 한다: {", ".join(codes)}. '
        '이유는 사용자에게 말하듯 "~해요" 말투로 쓴다. 요약에 있는 숫자만 쓰고, 금액은 "894,200원"처럼 쉼표와 원을 붙인다. '
        'planned_amount 같은 영어 필드 이름은 쓰지 말고 "계획 소비", "충동 소비", "외식"처럼 한국어로 쓴다. '
        '축마다 지표를 같은 기준으로 본다: 계획형(P)↔즉흥형(I)은 충동 소비 비율(impulse_rate), '
        '경험(X)↔소유(O)는 외식·배달·카페·문화 비율(experience_rate)과 쇼핑·미용 비율(goods_rate), '
        '가성비(V)↔가심비(E)는 카페·쇼핑·문화처럼 만족을 위한 지출 비율(satisfaction_rate)을 본다. '
        '정해진_글자에 있는 축은 반드시 그 글자를 쓰고, 이유도 그 글자에 맞게 쓴다. 나머지 축만 지표를 보고 고른다.'
    )
    user = json.dumps({'가계부_요약': req.summary, '지표': req.indicators, '이전_결과': req.previous, '정해진_글자': req.fixed,
                       '축': req.axes, '유형': req.types}, ensure_ascii=False)
    result = await ask_json(system, user)
    code = str(result.get('code', '')).upper()
    if code not in codes:
        raise HTTPException(status_code=502, detail='AI가 목록에 없는 유형을 골랐어요.')
    return {'code': code, 'reason': str(result.get('reason', ''))}


@app.post('/relevance')
async def relevance(req: RelevanceRequest):
    system = (
        '너는 절약 챌린지 모임 게시판의 관리자다. 게시글이 챌린지 주제(인증, 후기, 질문, 팁, 다짐 등)와 '
        '관련 있는지 판단한다. 반드시 {"related": true 또는 false, "reason": "한국어 한 문장"} '
        '형식의 JSON 으로만 답한다. reason 은 글쓴이에게 말하듯 "~해요" 말투로 쓴다.'
    )
    user = json.dumps({'챌린지': req.challenge, '게시글': req.post}, ensure_ascii=False)
    result = await ask_json(system, user)
    related = result.get('related')
    if not isinstance(related, bool):
        raise HTTPException(status_code=502, detail='AI 판단 형식이 올바르지 않아요.')
    return {'related': related, 'reason': str(result.get('reason', ''))}


@app.post('/chat')
async def chat(req: ChatRequest):
    """Agent 한 단계. 답(content) 또는 도구 호출 요청(tool_calls)을 그대로 돌려줍니다."""
    if not req.messages or len(req.messages) > MAX_CHAT_MESSAGES:
        raise HTTPException(status_code=400, detail=f'메시지는 1~{MAX_CHAT_MESSAGES}개여야 해요.')
    body = {'model': AI_MODEL, 'messages': req.messages}
    if req.tools:
        body['tools'] = req.tools
        body['tool_choice'] = req.tool_choice if req.tool_choice in ('auto', 'none') else 'auto'
    data = await post_ai('/chat/completions', body)
    try:
        message = data['choices'][0]['message']
    except (KeyError, IndexError, TypeError):
        raise HTTPException(status_code=502, detail='AI 응답 형식이 올바르지 않아요.')
    tool_calls = [
        {'id': c['id'], 'type': 'function',
         'function': {'name': c['function']['name'], 'arguments': c['function'].get('arguments') or '{}'}}
        for c in (message.get('tool_calls') or []) if c.get('type', 'function') == 'function'
    ]
    return {'content': message.get('content') or '', 'tool_calls': tool_calls, 'usage': usage_of(data)}


@app.post('/embed')
async def embed(req: EmbedRequest):
    """문장 목록 → 같은 순서의 벡터 목록"""
    texts = [t.strip()[:2000] for t in req.texts]
    if not texts or len(texts) > MAX_EMBED_TEXTS or not all(texts):
        raise HTTPException(status_code=400, detail=f'빈 문장 없이 1~{MAX_EMBED_TEXTS}개를 보내 주세요.')
    data = await post_ai('/embeddings', {'model': AI_EMBED_MODEL, 'input': texts})
    try:
        rows = sorted(data['data'], key=lambda row: row['index'])
        vectors = [row['embedding'] for row in rows]
    except (KeyError, TypeError):
        raise HTTPException(status_code=502, detail='임베딩 응답 형식이 올바르지 않아요.')
    if len(vectors) != len(texts):
        raise HTTPException(status_code=502, detail='임베딩 개수가 맞지 않아요.')
    return {'model': AI_EMBED_MODEL, 'vectors': vectors, 'usage': usage_of(data)}
