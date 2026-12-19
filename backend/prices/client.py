"""한국소비자원 참가격 생필품 가격 OpenAPI (공공데이터포털, XML)

공개 문서에 기능별 주소와 응답 태그가 자세히 나와 있지 않아서
- 주소는 '기능 이름'과 '기능 이름.do' 를 차례로 시도하고
- 응답은 태그 이름 후보를 여러 개 두고 읽습니다.
키를 받은 뒤 `python manage.py fetch_prices --check` 로 실제 응답을 확인할 수 있습니다.
"""
from django.conf import settings

from common.external import ExternalAPIError, get, require_key, xml_records

OPERATIONS = {
    'store': 'getStoreInfoSvc',
    'product': 'getProductInfoSvc',
    'price': 'getProductPriceInfoSvc',
    'standard': 'getStandardInfoSvc',
}


def pick(record, *names, default=''):
    for name in names:
        value = record.get(name)
        if value not in (None, ''):
            return value
    return default


def call(operation, params, key_tag):
    base = settings.PRICE_API_BASE.rstrip('/')
    name = OPERATIONS[operation]
    last_status = None
    for path in (name, f'{name}.do'):
        response = get(f'{base}/{path}', params)
        last_status = response.status_code
        # 공공데이터포털은 없는 주소에 404 대신 400 NO_OPENAPI_SERVICE_ERROR 를 줍니다.
        if response.status_code == 404 or 'NO_OPENAPI_SERVICE_ERROR' in response.text:
            continue
        if response.status_code != 200:
            raise ExternalAPIError(f'{name} 응답 코드 {response.status_code}: {response.text[:200]}')
        return xml_records(response.text, key_tag)
    raise ExternalAPIError(f'{name} 주소를 찾지 못했어요 (응답 코드 {last_status}). PRICE_API_BASE 를 확인해 주세요.')


def fetch_stores():
    return call('store', {'ServiceKey': require_key('DATA_GO_KR_KEY')}, 'entpId')


def fetch_products():
    return call('product', {'ServiceKey': require_key('DATA_GO_KR_KEY')}, 'goodId')


def fetch_kind_names():
    """{소분류 코드: 이름}. 실패하면 빈 dict (품목 이름은 코드로 대신 표시)"""
    try:
        rows = call('standard', {'ServiceKey': require_key('DATA_GO_KR_KEY'),
                                 'classCode': settings.PRICE_KIND_CLASS_CODE}, 'code')
    except ExternalAPIError:
        return {}
    return {row['code']: pick(row, 'codeName', 'codeNm', 'name', default=row['code']) for row in rows}


def fetch_prices(inspect_day, good_id):
    params = {'serviceKey': require_key('DATA_GO_KR_KEY'), 'goodInspectDay': inspect_day, 'goodId': good_id}
    return call('price', params, 'entpId')
