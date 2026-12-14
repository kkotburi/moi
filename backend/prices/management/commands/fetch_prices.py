"""참가격 상품·판매점·가격을 받아 Kind, Product, PriceSummary 에 저장합니다.

    python manage.py fetch_prices                 # 최근 금요일 2번
    python manage.py fetch_prices --weeks 4
    python manage.py fetch_prices --dates 20261204,20261211
    python manage.py fetch_prices --max-products 20   # 시험용
    python manage.py fetch_prices --check          # 응답 몇 건만 출력 (저장 안 함)

하루 호출 한도(2,000회)를 넘지 않도록 '상품 수 × 조사일 수'를 확인하세요.
"""
from collections import defaultdict
from datetime import date, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from common.external import ExternalAPIError
from prices import client
from prices.models import Kind, PriceSummary, Product
from prices.services import guess_store_type, normalize_volume, summarize_prices


def recent_fridays(count, today=None):
    today = today or timezone.localdate()
    days_back = (today.weekday() - 4) % 7 or 7  # 오늘이 금요일이면 지난주 금요일부터 (조사 결과가 늦게 올라옴)
    first = today - timedelta(days=days_back)
    return [first - timedelta(weeks=i) for i in range(count)]


class Command(BaseCommand):
    help = '참가격 생필품 가격 수집 (DATA_GO_KR_KEY 필요)'

    def add_arguments(self, parser):
        parser.add_argument('--weeks', type=int, default=2)
        parser.add_argument('--dates', help='YYYYMMDD 를 쉼표로 (금요일)')
        parser.add_argument('--max-products', type=int)
        parser.add_argument('--check', action='store_true')

    def handle(self, *args, **options):
        try:
            self.run(options)
        except ExternalAPIError as exc:
            raise CommandError(str(exc))

    def run(self, options):
        if options['dates']:
            dates = [date(int(d[:4]), int(d[4:6]), int(d[6:8])) for d in options['dates'].split(',')]
        else:
            dates = recent_fridays(options['weeks'])

        self.stdout.write('판매점 정보 받는 중...')
        stores = client.fetch_stores()
        store_types = {}
        for store in stores:
            store_type = guess_store_type(
                client.pick(store, 'entpName', 'entpNm'),
                client.pick(store, 'entpTypeCode', 'entpType', 'entpTypeCd'),
            )
            if store_type:
                store_types[store['entpId']] = store_type
        self.stdout.write(f'  판매점 {len(stores)}곳 (종류를 알아낸 곳 {len(store_types)})')

        self.stdout.write('상품 정보 받는 중...')
        products = client.fetch_products()
        kind_names = client.fetch_kind_names()
        self.stdout.write(f'  상품 {len(products)}개, 품목 이름 {len(kind_names)}개')

        if options['check']:
            self.stdout.write(f'판매점 예시: {stores[:2]}')
            self.stdout.write(f'상품 예시: {products[:2]}')
            if products:
                sample = client.fetch_prices(dates[0].strftime('%Y%m%d'), products[0]['goodId'])
                self.stdout.write(f'가격 예시 ({dates[0]}): {sample[:2]}')
            return

        if options['max_products']:
            products = products[:options['max_products']]
        saved_products = self.save_products(products, kind_names)

        total = 0
        for day in dates:
            inspect_day = day.strftime('%Y%m%d')
            groups = defaultdict(list)
            for product in saved_products:
                for row in client.fetch_prices(inspect_day, product.source_id):
                    store_type = store_types.get(row.get('entpId'))
                    try:
                        price = int(float(client.pick(row, 'goodPrice', 'price', default='0')))
                    except ValueError:
                        continue
                    if not store_type or price <= 0:
                        continue
                    is_sale = 'Y' in (client.pick(row, 'goodDcYn', 'dcYn') + client.pick(row, 'plusoneYn'))
                    groups[(product.id, store_type)].append((price, is_sale))
            with transaction.atomic():
                for (product_id, store_type), rows in groups.items():
                    PriceSummary.objects.update_or_create(
                        product_id=product_id, store_type=store_type, surveyed_on=day,
                        defaults=summarize_prices(rows),
                    )
            total += len(groups)
            self.stdout.write(f'  {day}: 요약 {len(groups)}건')
        self.stdout.write(self.style.SUCCESS(f'완료: 상품 {len(saved_products)}개, 가격 요약 {total}건'))

    @transaction.atomic
    def save_products(self, rows, kind_names):
        saved = []
        for row in rows:
            name = client.pick(row, 'goodName', 'goodNm')
            if not name:
                continue
            kind_code = client.pick(row, 'goodSmlclsCode', 'goodSmlclsCd', default='etc')
            kind, _ = Kind.objects.update_or_create(
                code=kind_code, defaults={'name': kind_names.get(kind_code, f'분류 {kind_code}')},
            )
            volume, unit = normalize_volume(
                client.pick(row, 'goodTotalCnt'), client.pick(row, 'goodTotalDivCode', 'goodTotalDivCd'),
            )
            product, _ = Product.objects.update_or_create(
                source_id=row['goodId'],
                defaults={
                    'name': name, 'kind': kind, 'volume': volume, 'unit': unit,
                    'maker': client.pick(row, 'productEntpName', 'makerName')[:50],
                },
            )
            saved.append(product)
        return saved
