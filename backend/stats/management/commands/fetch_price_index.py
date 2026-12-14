"""한국은행 ECOS 소비자물가지수(901Y009, 월별)를 PriceIndex 에 저장합니다.

    python manage.py fetch_price_index            # 최근 25개월 (1년 전 같은 달과 비교하려면 13개월 이상 필요)
    python manage.py fetch_price_index --months 37
"""
from datetime import date
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from common.external import ExternalAPIError, get, require_key
from stats.models import PriceIndex

ECOS_URL = 'https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/{start}/{end}/{stat}/M/{from_}/{to}'
PAGE = 1000


def month_shift(day, months):
    index = day.year * 12 + day.month - 1 + months
    return date(index // 12, index % 12 + 1, 1)


class Command(BaseCommand):
    help = '소비자물가지수 수집 (ECOS_API_KEY 필요)'

    def add_arguments(self, parser):
        parser.add_argument('--months', type=int, default=25)

    def handle(self, *args, **options):
        try:
            key = require_key('ECOS_API_KEY')
            today = timezone.localdate().replace(day=1)
            from_, to = month_shift(today, -(options['months'] - 1)), today
            rows = self.fetch_all(key, from_.strftime('%Y%m'), to.strftime('%Y%m'))
        except ExternalAPIError as exc:
            raise CommandError(str(exc))

        objects = []
        for row in rows:
            try:
                value = Decimal(str(row.get('DATA_VALUE', '')).replace(',', ''))
                time = row['TIME']
                month = date(int(time[:4]), int(time[4:6]), 1)
            except (InvalidOperation, KeyError, ValueError):
                continue
            objects.append(PriceIndex(
                item_code=row.get('ITEM_CODE1', '')[:30], item_name=row.get('ITEM_NAME1', '')[:60],
                year_month=month, value=value,
            ))
        PriceIndex.objects.bulk_create(
            objects, batch_size=1000, update_conflicts=True,
            unique_fields=['item_code', 'year_month'], update_fields=['item_name', 'value'],
        )
        self.stdout.write(self.style.SUCCESS(f'물가지수 {len(objects)}건 저장 ({from_:%Y-%m} ~ {to:%Y-%m})'))

    def fetch_all(self, key, from_, to):
        rows, start = [], 1
        while True:
            url = ECOS_URL.format(key=key, start=start, end=start + PAGE - 1,
                                  stat=settings.ECOS_CPI_STAT_CODE, from_=from_, to=to)
            response = get(url)
            try:
                data = response.json()
            except ValueError:
                raise ExternalAPIError(f'ECOS 응답을 읽지 못했어요: {response.text[:200]}')
            if 'RESULT' in data:  # 오류 또는 결과 없음
                result = data['RESULT']
                if result.get('CODE') == 'INFO-200' and rows:
                    break
                raise ExternalAPIError(f"ECOS {result.get('CODE')}: {result.get('MESSAGE')}")
            body = data.get('StatisticSearch', {})
            page_rows = body.get('row', [])
            rows.extend(page_rows)
            total = int(body.get('list_total_count', 0))
            start += PAGE
            if not page_rows or start > total:
                break
        return rows
