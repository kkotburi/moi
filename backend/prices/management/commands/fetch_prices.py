"""참가격 상품·판매점·가격을 받아 Kind, Product, Store, StoreProductPrice, PriceSummary 에 저장합니다.

    python manage.py fetch_prices                 # 최근 금요일 4번 중 가격이 올라온 날만
    python manage.py fetch_prices --weeks 8
    python manage.py fetch_prices --dates 20261204,20261211
    python manage.py fetch_prices --max-products 20   # 시험용
    python manage.py fetch_prices --check          # 응답 몇 건만 출력 (저장 안 함)
    python manage.py fetch_prices --stores-only    # 판매점(주소·좌표)만 갱신

판매점 좌표는 참가격 원본에 있는 값을 쓰고, 없거나 틀리면 좌표 CSV(entpId, 위도, 경도)의 값을 씁니다.
CSV 는 backend/data/raw/store_coords.csv 에 두거나 --store-coords 로 알려 줍니다.

참가격 조사는 2주마다(금요일) 하고 결과가 늦게 올라와서, 최근 금요일 중 가격이 없는 날이 섞입니다.
그래서 조사일마다 먼저 상품 몇 개로 가격이 있는지 확인하고, 없으면 그날은 건너뜁니다.
하루 호출 한도(2,000회)를 넘지 않도록 '상품 수 × 가격이 있는 조사일 수'를 확인하세요.
"""
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from common.external import ExternalAPIError
from prices import client
from prices.geo import read_points, valid_point
from prices.models import Kind, PriceSummary, Product, Store, StoreProductPrice
from prices.regions import store_region
from prices.services import guess_store_type, normalize_volume, summarize_prices


STORE_COORDS_CSV = 'store_coords.csv'
KEEP_SURVEYS = 2  # 매장별 가격을 남길 조사일 수 (상품마다). 오래된 가격 변화는 PriceSummary 로 봄
PROBE_PRODUCTS = 3  # 조사일에 가격이 있는지 확인할 때 물어볼 상품 수


def has_prices(inspect_day, products):
    """상품 몇 개만 물어봐서 그날 가격이 올라왔는지 확인 (없는 날 전체 상품을 부르지 않도록)"""
    return any(client.fetch_prices(inspect_day, product.source_id) for product in products[:PROBE_PRODUCTS])


def recent_fridays(count, today=None):
    today = today or timezone.localdate()
    days_back = (today.weekday() - 4) % 7 or 7  # 오늘이 금요일이면 지난주 금요일부터 (조사 결과가 늦게 올라옴)
    first = today - timedelta(days=days_back)
    return [first - timedelta(weeks=i) for i in range(count)]


def is_yes(row, *names):
    return client.pick(row, *names).upper() == 'Y'


class Command(BaseCommand):
    help = '참가격 생필품 가격 수집 (DATA_GO_KR_KEY 필요)'

    def add_arguments(self, parser):
        parser.add_argument('--weeks', type=int, default=4)
        parser.add_argument('--dates', help='YYYYMMDD 를 쉼표로 (금요일)')
        parser.add_argument('--max-products', type=int)
        parser.add_argument('--store-coords', help='판매점 좌표 CSV 경로')
        parser.add_argument('--stores-only', action='store_true')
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

        points = self.read_store_points(options['store_coords'])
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

        if options['stores_only']:
            self.save_stores(stores, store_types, points)
            return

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
        store_ids = self.save_stores(stores, store_types, points)

        total = 0
        for day in dates:
            inspect_day = day.strftime('%Y%m%d')
            if not has_prices(inspect_day, saved_products):
                self.stdout.write(f'  {day}: 가격 없음 (조사일이 아니거나 아직 안 올라옴), 건너뜀')
                continue
            groups = defaultdict(list)
            store_prices = {}  # 같은 매장·상품이 두 번 오면 마지막 값
            for product in saved_products:
                for row in client.fetch_prices(inspect_day, product.source_id):
                    store_type = store_types.get(row.get('entpId'))
                    try:
                        price = int(float(client.pick(row, 'goodPrice', 'price', default='0')))
                    except ValueError:
                        continue
                    if not store_type or price <= 0:
                        continue
                    is_sale, is_plus_one = is_yes(row, 'goodDcYn', 'dcYn'), is_yes(row, 'plusoneYn')
                    store_id = store_ids[row['entpId']]
                    store_prices[(store_id, product.id)] = StoreProductPrice(
                        store_id=store_id, product=product, surveyed_on=day,
                        price=price, is_sale=is_sale, is_plus_one=is_plus_one,
                    )
                    groups[(product.id, store_type)].append((price, is_sale or is_plus_one))
            with transaction.atomic():
                for (product_id, store_type), rows in groups.items():
                    PriceSummary.objects.update_or_create(
                        product_id=product_id, store_type=store_type, surveyed_on=day,
                        defaults=summarize_prices(rows),
                    )
                StoreProductPrice.objects.bulk_create(
                    store_prices.values(), batch_size=2000, update_conflicts=True,
                    unique_fields=['store', 'product', 'surveyed_on'],
                    update_fields=['price', 'is_sale', 'is_plus_one'],
                )
            total += len(groups)
            self.stdout.write(f'  {day}: 요약 {len(groups)}건, 매장별 가격 {len(store_prices)}건')
        self.delete_old_store_prices()
        self.stdout.write(self.style.SUCCESS(f'완료: 상품 {len(saved_products)}개, 가격 요약 {total}건'))

    def read_store_points(self, path):
        path = Path(path) if path else Path(settings.RAW_DATA_DIR) / STORE_COORDS_CSV
        if not path.exists():
            if path.name != STORE_COORDS_CSV:
                raise CommandError(f'{path} 가 없어요.')
            return {}
        try:
            return read_points(path)
        except (ValueError, UnicodeDecodeError) as exc:
            raise CommandError(f'판매점 좌표 CSV({path.name})를 읽지 못했어요. {exc}')

    def save_stores(self, rows, store_types, points):
        """종류를 알아낸 판매점만 저장 → {판매점 번호: Store id}"""
        saved_points = {source_id: (lat, lng) for source_id, lat, lng
                        in Store.objects.values_list('source_id', 'latitude', 'longitude')}
        stores = []
        for row in rows:
            if row['entpId'] not in store_types:
                continue
            name = client.pick(row, 'entpName', 'entpNm')
            old_address = client.pick(row, 'plmkAddrBasic')
            address = ' '.join((client.pick(row, 'roadAddrBasic') or old_address).split())
            sido, sigungu = store_region(client.pick(row, 'entpAreaCode'), address, old_address)
            # 원본은 이름과 반대로 xMapCoord 가 위도, yMapCoord 가 경도
            point = valid_point(row.get('xMapCoord'), row.get('yMapCoord'))
            if point[0] is None:
                point = points.get(row['entpId']) or saved_points.get(row['entpId'], point)
            stores.append(Store(
                source_id=row['entpId'], name=name[:100], store_type=store_types[row['entpId']],
                address=address[:200], sido=sido, sigungu=sigungu[:30],
                latitude=point[0], longitude=point[1],
                is_physical='본사' not in name,  # 편의점은 매장이 아니라 본사 주소로 올라옴
            ))
        Store.objects.bulk_create(
            stores, batch_size=500, update_conflicts=True, unique_fields=['source_id'],
            update_fields=['name', 'store_type', 'address', 'sido', 'sigungu', 'latitude', 'longitude', 'is_physical'],
        )
        visitable = [store for store in stores if store.is_physical]
        located = sum(store.latitude is not None for store in visitable)
        self.stdout.write(f'  저장한 판매점 {len(stores)}곳 (방문할 수 있는 {len(visitable)}곳 중 좌표 있음 {located}곳)')
        return dict(Store.objects.values_list('source_id', 'id'))

    @transaction.atomic
    def delete_old_store_prices(self):
        """상품마다 최근 KEEP_SURVEYS 번보다 오래된 매장별 가격을 지움"""
        days = defaultdict(list)
        for product_id, day in StoreProductPrice.objects.values_list('product_id', 'surveyed_on').distinct():
            days[product_id].append(day)
        old = defaultdict(list)
        for product_id, found in days.items():
            for day in sorted(found, reverse=True)[KEEP_SURVEYS:]:
                old[day].append(product_id)
        for day, product_ids in old.items():
            StoreProductPrice.objects.filter(surveyed_on=day, product_id__in=product_ids).delete()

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
