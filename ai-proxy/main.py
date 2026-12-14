"""모이 AI Proxy (FastAPI)

Django 만 서버 안(127.0.0.1)에서 이 서버를 부릅니다. AI 키는 여기 .env 에만 둡니다.
- POST /mbti       가계부 기간 요약 → 소비 MBTI 유형 코드와 이유
- POST /relevance  챌린지 정보 + 모임 글 → 관련 있는지와 이유
- GET  /health     살아 있는지 확인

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
AI_MODEL = os.getenv('AI_MODEL', 'gpt-5-nano')
AI_TIMEOUT = float(os.getenv('AI_TIMEOUT', '12'))

app = FastAPI(title='moi ai-proxy')


# ------------------------------------------------------------------ 요청 형식
class MbtiRequest(BaseModel):
    summary: dict[str, Any]
    axes: list[dict[str, Any]]
    types: list[dict[str, Any]]


class RelevanceRequest(BaseModel):
    challenge: dict[str, Any]
    post: dict[str, Any]


# ------------------------------------------------------------------ AI 호출
async def ask_json(system: str, user: str) -> dict:
    """채팅 완성 API 를 불러 JSON 객체 하나를 받습니다."""
    if not AI_API_KEY:
        raise HTTPException(status_code=503, detail='AI_API_KEY 가 설정되지 않았어요.')
    body = {
        'model': AI_MODEL,
        'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}],
        'response_format': {'type': 'json_object'},
    }
    try:
        async with httpx.AsyncClient(timeout=AI_TIMEOUT) as client:
            response = await client.post(
                f'{AI_BASE_URL}/chat/completions',
                headers={'Authorization': f'Bearer {AI_API_KEY}'},
                json=body,
            )
            response.raise_for_status()
            text = response.json()['choices'][0]['message']['content']
            return json.loads(text)
    except (httpx.HTTPError, KeyError, IndexError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f'AI 응답을 받지 못했어요: {exc.__class__.__name__}')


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
        '이유에는 요약에 있는 숫자만 쓰고, 금액은 숫자와 쉼표로만 쓴다.'
    )
    user = json.dumps({'가계부_요약': req.summary, '축': req.axes, '유형': req.types}, ensure_ascii=False)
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
        '형식의 JSON 으로만 답한다.'
    )
    user = json.dumps({'챌린지': req.challenge, '게시글': req.post}, ensure_ascii=False)
    result = await ask_json(system, user)
    related = result.get('related')
    if not isinstance(related, bool):
        raise HTTPException(status_code=502, detail='AI 판단 형식이 올바르지 않아요.')
    return {'related': related, 'reason': str(result.get('reason', ''))}
