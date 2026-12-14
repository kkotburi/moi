"""ai-proxy(FastAPI) 호출.

Django 안에서 AI를 부를 때는 반드시 이 함수만 씁니다.
AI 서버가 꺼져 있거나 응답이 이상하면 AIUnavailable 을 던지므로,
부르는 쪽에서 '판단 보류' 같은 대체 동작을 정해야 합니다.
"""
import requests
from django.conf import settings


class AIUnavailable(Exception):
    pass


def call_ai(path, payload, timeout=None):
    url = f"{settings.AI_PROXY_URL.rstrip('/')}{path}"
    try:
        response = requests.post(url, json=payload, timeout=timeout or settings.AI_TIMEOUT)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as exc:
        raise AIUnavailable(str(exc)) from exc
