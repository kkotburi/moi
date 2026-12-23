"""참가격 판매점 주소 → 착한가격업소와 같은 시도·시군구 이름

참가격 주소는 '경기'와 '경기도', '강원도'처럼 표기가 섞여 있고 2026년에 바뀐 행정구역 이름도 반영되지 않아서,
지역 선택지로 쓰는 착한가격업소의 이름에 맞춥니다.
"""

# 판매점 정보 API 의 지역 코드(entpAreaCode) 앞 4자리 → 시도
SIDO_BY_AREA = {
    '0201': '서울특별시', '0202': '전남광주통합특별시', '0203': '대구광역시', '0204': '대전광역시',
    '0205': '부산광역시', '0206': '울산광역시', '0207': '인천광역시', '0208': '강원특별자치도',
    '0209': '경기도', '0210': '경상남도', '0211': '경상북도', '0212': '전남광주통합특별시',
    '0213': '전북특별자치도', '0214': '충청남도', '0215': '충청북도', '0216': '제주특별자치도',
    '0217': '세종특별자치시', '0218': '전남광주통합특별시',
}

YEONGJONG = ('영종', '운서', '운남', '운북', '중산동', '을왕', '남북동', '덕교', '무의', '공항')
GEOMDAN = ('검단', '마전', '당하', '원당', '불로', '대곡', '금곡', '오류', '왕길')


def _incheon(name, address):
    """이름이 바뀌거나 나뉜 인천의 구"""
    if name == '남구':
        return '미추홀구'
    if name == '동구':
        return '제물포구'
    if name == '중구':
        return '영종구' if any(word in address for word in YEONGJONG) else '제물포구'
    if name == '서구':
        return '검단구' if any(word in address for word in GEOMDAN) else '서해구'
    return name


def store_region(area_code, address, extra=''):
    """→ (시도, 시군구). 알 수 없으면 빈 문자열. extra 는 동 이름을 찾을 때만 쓰는 나머지 주소"""
    sido = SIDO_BY_AREA.get((area_code or '')[:4], '')
    if sido == '세종특별자치시':  # 시군구가 없는 곳
        return sido, sido
    words = (address or '').split()
    sigungu = words[1] if len(words) > 1 else ''
    if sido == '인천광역시':
        sigungu = _incheon(sigungu, f'{address} {extra}')
    return sido, sigungu
