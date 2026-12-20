"""KOSIS 가계동향조사 '가구원수별 가구당 월평균 가계수지'를 HouseholdSpending 에 저장합니다.

    python manage.py fetch_household
    python manage.py fetch_household --check      # 응답 몇 건만 출력 (저장 안 함)

통계표 번호·분류 코드는 settings.KOSIS_HOUSEHOLD (backend/.env 로 바꿀 수 있음).
mapping.py 에 있는 지출 항목(음식·숙박, 교통 등)과 1인·2인·3인 가구 행만 저장합니다.
"""
import re

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from common.external import ExternalAPIError, get, require_key
from stats.mapping import all_household_names, normalize
from stats.models import HouseholdSpending

KOSIS_URL = 'https://kosis.kr/openapi/Param/statisticsParameterData.do'
SIZE_PATTERN = re.compile(r'^([123])\s*인')


def parse_row(row, wanted):
    """한 행에서 (가구원 수, 항목 코드, 항목 이름, 금액, 연도)를 찾습니다. 맞지 않으면 None"""
    pairs = [(row.get(f'C{i}'), row.get(f'C{i}_NM')) for i in range(1, 9) if row.get(f'C{i}_NM')]
    pairs.append((row.get('ITM_ID'), row.get('ITM_NM')))
    size, item = None, None
    for code, name in pairs:
        name = (name or '').strip()
        match = SIZE_PATTERN.match(name)
        if match and size is None:
            size = int(match.group(1))
        elif normalize(name) in wanted and item is None:
            item = (code or normalize(name), name)
    if size is None or item is None:
        return None
    try:
        amount = float(str(row.get('DT', '')).replace(',', ''))
    except ValueError:
        return None
    unit = row.get('UNIT_NM', '')
    if '천원' in unit:
        amount *= 1000
    year = int(str(row.get('PRD_DE', ''))[:4])
    return size, item[0], item[1], int(round(amount)), year


class Command(BaseCommand):
    help = '가계동향조사 수집 (KOSIS_API_KEY 필요)'

    def add_arguments(self, parser):
        parser.add_argument('--check', action='store_true')

    def handle(self, *args, **options):
        conf = settings.KOSIS_HOUSEHOLD
        params = {
            'method': 'getList', 'format': 'json', 'jsonVD': 'Y',
            'orgId': conf['orgId'], 'tblId': conf['tblId'], 'itmId': conf['itmId'],
            'objL1': conf['objL1'], 'prdSe': conf['prdSe'], 'newEstPrdCnt': 1,
        }
        if conf.get('objL2'):
            params['objL2'] = conf['objL2']
        try:
            params['apiKey'] = require_key('KOSIS_API_KEY')
            response = get(KOSIS_URL, params)
            data = response.json()
        except ExternalAPIError as exc:
            raise CommandError(str(exc))
        except ValueError:
            raise CommandError(f'KOSIS 응답을 읽지 못했어요: {response.text[:200]}')
        if isinstance(data, dict):
            raise CommandError(f"KOSIS 오류 {data.get('err')}: {data.get('errMsg')} "
                               f"(통계표 {conf['tblId']} 와 분류 설정을 확인해 주세요)")
        if options['check']:
            self.stdout.write(f'{len(data)}행. 예시: {data[:3]}')
            return

        wanted = all_household_names()
        latest = {}
        for row in data:
            # 가구 구분(전체가구·근로자가구·근로자외가구)이 함께 오는 표는 전체가구만 씁니다.
            if '근로자' in (row.get('ITM_NM') or ''):
                continue
            parsed = parse_row(row, wanted)
            if parsed is None:
                continue
            size, code, name, amount, year = parsed
            key = (size, code)
            if key not in latest or latest[key][3] < year:
                latest[key] = (name, amount, code, year)
        if not latest:
            raise CommandError('저장할 행이 없어요. --check 로 응답을 보고 KOSIS_HOUSEHOLD_* 설정을 바꿔 주세요.')
        for (size, code), (name, amount, _, year) in latest.items():
            HouseholdSpending.objects.update_or_create(
                year=year, household_size=size, item_code=code[:30],
                defaults={'item_name': name[:60], 'monthly_amount': amount,
                          'source': f"KOSIS {conf['orgId']}/{conf['tblId']}"},
            )
        self.stdout.write(self.style.SUCCESS(f'가계동향 {len(latest)}건 저장'))
