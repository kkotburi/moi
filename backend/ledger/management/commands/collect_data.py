"""외부 데이터를 한 번에 받습니다. 키가 있는 것만 실행하고, 없는 것은 건너뜁니다.

    python manage.py collect_data

1) 기본 데이터(카테고리, 소비 MBTI)  → loaddata
2) 착한가격업소 CSV (backend/data/raw/)  → import_shops
3) 참가격 (DATA_GO_KR_KEY)            → fetch_prices
4) 소비자물가지수 (ECOS_API_KEY)       → fetch_price_index
5) 가계동향조사 (KOSIS_API_KEY)        → fetch_household
"""
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

STEPS = [
    ('착한가격업소 CSV', None, 'import_shops'),
    ('참가격 생필품 가격', 'DATA_GO_KR_KEY', 'fetch_prices'),
    ('소비자물가지수', 'ECOS_API_KEY', 'fetch_price_index'),
    ('가계동향조사', 'KOSIS_API_KEY', 'fetch_household'),
]


class Command(BaseCommand):
    help = '기본 데이터와 외부 데이터를 한 번에 넣기'

    def add_arguments(self, parser):
        parser.add_argument('--skip-defaults', action='store_true', help='카테고리·MBTI 기본 데이터를 넣지 않음')

    def handle(self, *args, **options):
        if not options['skip_defaults']:
            self.stdout.write(self.style.MIGRATE_HEADING('기본 데이터'))
            call_command('loaddata', 'categories', 'survey', stdout=self.stdout)

        results = []
        for label, key_name, command in STEPS:
            self.stdout.write(self.style.MIGRATE_HEADING(label))
            if key_name and not getattr(settings, key_name, ''):
                self.stdout.write(f'  {key_name} 가 비어 있어 건너뜀')
                results.append((label, '건너뜀 (키 없음)'))
                continue
            try:
                call_command(command, stdout=self.stdout)
                results.append((label, '완료'))
            except CommandError as exc:
                self.stdout.write(self.style.WARNING(f'  실패: {exc}'))
                results.append((label, f'실패: {exc}'))

        self.stdout.write(self.style.MIGRATE_HEADING('결과'))
        for label, result in results:
            self.stdout.write(f'  {label}: {result}')
