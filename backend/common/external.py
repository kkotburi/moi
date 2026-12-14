"""외부 공공데이터 API 공통 도구 (수집 명령어에서만 사용, 화면 요청 때는 부르지 않음)"""
import xml.etree.ElementTree as ET
from urllib.parse import unquote

import requests
from django.conf import settings


class ExternalAPIError(Exception):
    pass


def require_key(name):
    value = getattr(settings, name, '')
    if not value:
        raise ExternalAPIError(f'{name} 가 비어 있어요. backend/.env 에 키를 넣어 주세요.')
    # 공공데이터포털의 'Encoding' 키를 넣어도 동작하도록 한 번 풀어 줍니다.
    return unquote(value) if '%' in value else value


def get(url, params=None):
    try:
        response = requests.get(url, params=params, timeout=settings.EXTERNAL_API_TIMEOUT)
    except requests.RequestException as exc:
        raise ExternalAPIError(f'요청 실패: {exc}') from exc
    return response


def xml_records(text, key_tag):
    """XML에서 key_tag 를 자식으로 가진 '기록' 요소를 모두 dict 로 돌려줍니다.

    태그 이름이 item 이든 iros.openapi.service.vo.goodVO 든 상관없이 읽기 위해
    '자식이 모두 글자만 가진 요소이고, 그중 key_tag 가 있는 요소'를 기록으로 봅니다.
    """
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ExternalAPIError(f'XML 을 읽지 못했어요: {text[:200]}') from exc

    # 공공데이터포털 공통 오류 (키 미등록, 호출 한도 초과 등)
    auth_msg = root.findtext('.//returnAuthMsg')
    if auth_msg and auth_msg.strip() not in ('', 'NORMAL_CODE', 'NORMAL SERVICE.'):
        reason = root.findtext('.//returnReasonCode') or ''
        raise ExternalAPIError(f'공공데이터포털 오류: {auth_msg.strip()} ({reason.strip()})')
    code = (root.findtext('.//resultCode') or '').strip()
    if code and code not in ('00', '0', '000', 'INFO-000', 'NORMAL_CODE'):
        msg = (root.findtext('.//resultMsg') or '').strip()
        # 결과 없음은 오류가 아님
        if code not in ('03', 'INFO-200'):
            raise ExternalAPIError(f'API 오류 {code}: {msg}')

    records = []
    for element in root.iter():
        children = list(element)
        if not children or any(len(child) for child in children):
            continue
        if any(child.tag == key_tag for child in children):
            records.append({child.tag: (child.text or '').strip() for child in children})
    return records
