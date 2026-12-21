"""좌표 확인과 거리 계산 (주변 절약 판매처)"""
import csv
import math
from decimal import Decimal

LAT_RANGE = (33, 39)  # 국내 범위
LNG_RANGE = (124, 132)
KM_PER_LAT = 111.0  # 위도 1도의 거리. 실제(약 111.2km)보다 조금 작게 잡아 경계 상자가 반경보다 좁아지지 않게 함


def valid_point(lat, lng):
    """→ (위도, 경도) Decimal. 위·경도가 바뀌어 있으면 바로잡고, 국내가 아니거나 숫자가 아니면 (None, None)"""
    try:
        lat, lng = float(lat), float(lng)
    except (TypeError, ValueError):
        return None, None
    if LAT_RANGE[0] <= lng <= LAT_RANGE[1] and LNG_RANGE[0] <= lat <= LNG_RANGE[1]:
        lat, lng = lng, lat
    if not (LAT_RANGE[0] <= lat <= LAT_RANGE[1] and LNG_RANGE[0] <= lng <= LNG_RANGE[1]):
        return None, None
    return Decimal(f'{lat:.6f}'), Decimal(f'{lng:.6f}')


def distance_km(lat1, lng1, lat2, lng2):
    """두 지점의 직선거리 (Haversine)"""
    lat1, lng1, lat2, lng2 = (math.radians(float(v)) for v in (lat1, lng1, lat2, lng2))
    a = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2)
    return 2 * 6371.0088 * math.asin(math.sqrt(a))


def bounding_box(lat, lng, radius_km):
    """반경을 모두 담는 상자 → (최소 위도, 최대 위도, 최소 경도, 최대 경도)"""
    lat, lng = float(lat), float(lng)
    d_lat = radius_km / KM_PER_LAT
    # 북쪽으로 갈수록 경도 1도가 짧아지므로 상자의 북쪽 끝을 기준으로 함
    d_lng = radius_km / (KM_PER_LAT * math.cos(math.radians(lat + d_lat)))
    return lat - d_lat, lat + d_lat, lng - d_lng, lng + d_lng


def read_points(path):
    """entpId, 위도, 경도 열이 있는 CSV → {entpId: (위도, 경도)} (쓸 수 있는 좌표만)"""
    with open(path, encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        missing = {'entpId', '위도', '경도'} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"빠진 열: {', '.join(sorted(missing))}")
        points = {(row['entpId'] or '').strip(): valid_point(row['위도'], row['경도']) for row in reader}
    return {key: point for key, point in points.items() if key and point[0] is not None}
