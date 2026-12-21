"""착한가격업소 CSV(행정안전부, 공공데이터포털 3045247)를 GoodPriceShop, ShopMenu 에 저장합니다.

    python manage.py import_shops                       # backend/data/raw/ 에서 CSV 자동으로 찾기
    python manage.py import_shops 경로.csv --base-date 2026-09-30

열: 시도, 시군, 업종, 업소명, 주소, 메뉴1, 가격1 ... 메뉴4, 가격4 (선택: 위도, 경도)
원본에는 좌표가 없어서 위도·경도 열은 따로 채워 넣은 CSV 에만 있습니다. 비어 있으면 저장된 좌표를 그대로 둡니다.
메뉴 가격이 범위면 낮은 값, '시가'처럼 숫자가 아니면 그 메뉴는 넣지 않습니다.
"""
import csv
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from prices.geo import valid_point
from prices.models import GoodPriceShop, ShopMenu
from prices.services import parse_menu_price

REQUIRED = ['시도', '시군', '업종', '업소명', '주소']


def read_rows(path):
    for encoding in ('utf-8-sig', 'cp949'):
        try:
            with open(path, encoding=encoding, newline='') as f:
                return list(csv.DictReader(f))
        except UnicodeDecodeError:
            continue
    raise CommandError(f'{path} 의 글자 인코딩을 읽지 못했어요.')


def find_csv():
    folder = Path(settings.RAW_DATA_DIR)
    for path in sorted(folder.glob('*.csv')):
        rows = read_rows(path)
        if rows and all(col in rows[0] for col in REQUIRED):
            return path, rows
    return None, None


class Command(BaseCommand):
    help = '착한가격업소 CSV 넣기'

    def add_arguments(self, parser):
        parser.add_argument('path', nargs='?')
        parser.add_argument('--base-date', help='데이터 기준일 YYYY-MM-DD (기본: 오늘)')

    def handle(self, *args, **options):
        if options['path']:
            path, rows = Path(options['path']), read_rows(options['path'])
        else:
            path, rows = find_csv()
            if path is None:
                raise CommandError(f'{settings.RAW_DATA_DIR} 에 착한가격업소 CSV 가 없어요.')
        if not rows or any(col not in rows[0] for col in REQUIRED):
            raise CommandError(f'열 이름이 달라요. 필요한 열: {REQUIRED}')
        base_date = date.fromisoformat(options['base_date']) if options['base_date'] else timezone.localdate()
        shops, menus = self.save(rows, base_date)
        self.stdout.write(self.style.SUCCESS(f'{path.name}: 가게 {shops}곳, 메뉴 {menus}개'))
        located = GoodPriceShop.objects.filter(latitude__isnull=False).count()
        self.stdout.write(f'  좌표가 있는 가게 {located}곳')

    @transaction.atomic
    def save(self, rows, base_date):
        existing = {(s.name, s.address): s for s in GoodPriceShop.objects.all()}
        parsed, seen = [], set()
        for row in rows:
            name, address = (row.get('업소명') or '').strip()[:100], (row.get('주소') or '').strip()[:200]
            if not name or not address or (name, address) in seen:
                continue
            seen.add((name, address))
            menus = []
            for i in range(1, 5):
                menu_name = (row.get(f'메뉴{i}') or '').strip()[:50]
                price = parse_menu_price(row.get(f'가격{i}'))
                if menu_name and price:
                    menus.append((i, menu_name, price))
            fields = {
                'sido': (row.get('시도') or '').strip()[:20],
                'sigungu': (row.get('시군') or '').strip()[:30],
                'business_type': (row.get('업종') or '').strip()[:30],
                'base_date': base_date,
            }
            latitude, longitude = valid_point(row.get('위도'), row.get('경도'))
            if latitude is not None:
                fields.update(latitude=latitude, longitude=longitude)
            parsed.append((name, address, fields, menus))

        to_create, to_update = [], []
        for name, address, fields, _ in parsed:
            shop = existing.get((name, address))
            if shop is None:
                to_create.append(GoodPriceShop(name=name, address=address, **fields))
            else:
                for key, value in fields.items():
                    setattr(shop, key, value)
                to_update.append(shop)
        GoodPriceShop.objects.bulk_create(to_create, batch_size=1000)
        GoodPriceShop.objects.bulk_update(
            to_update, ['sido', 'sigungu', 'business_type', 'base_date', 'latitude', 'longitude'], batch_size=1000)

        ids = {(n, a): i for n, a, i in GoodPriceShop.objects.values_list('name', 'address', 'id')}
        ShopMenu.objects.filter(shop_id__in=[ids[(n, a)] for n, a, _, _ in parsed]).delete()
        menu_objects = [
            ShopMenu(shop_id=ids[(name, address)], order=order, name=menu_name, price=price)
            for name, address, _, menus in parsed for order, menu_name, price in menus
        ]
        ShopMenu.objects.bulk_create(menu_objects, batch_size=2000)
        return len(parsed), len(menu_objects)
