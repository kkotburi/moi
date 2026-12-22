from django.db import migrations

# (code, 이름, 순서, 색, 새로 만들 때 쓸 pk). fixtures/categories.json 과 같게 유지
CATEGORIES = [
    ('groceries', '생필품', 1, '#81C784', 1),
    ('food', '식료품', 2, '#AED581', 11),
    ('eating_out', '외식', 3, '#FF8A65', 2),
    ('delivery', '배달', 4, '#F06292', 3),
    ('cafe', '카페·간식', 5, '#A1887F', 4),
    ('transport', '교통', 6, '#4FC3F7', 5),
    ('housing', '주거·공과금', 7, '#BA68C8', 12),
    ('telecom', '통신', 8, '#9575CD', 6),
    ('subscription', '보험·구독', 9, '#7986CB', 7),
    ('shopping', '쇼핑·미용', 10, '#FFD54F', 8),
    ('medical', '의료·병원', 11, '#E57373', 13),
    ('culture', '문화·여가', 12, '#4DB6AC', 9),
    ('etc', '기타', 13, '#90A4AE', 10),
]


def forwards(apps, schema_editor):
    """카테고리 10종 → 13종 (12/22): 식료품·주거·공과금·의료·병원 추가, 구독 → 보험·구독, 순서 다시 정함

    카테고리가 아직 없는 새 DB 는 그대로 둡니다 (loaddata categories 가 넣음).
    기존 기록은 옮기지 않습니다. 예전 '생필품' 기록에는 식료품과 생활용품이 섞여 있어 자동으로 나눌 수 없습니다.
    """
    Category = apps.get_model('ledger', 'Category')
    if not Category.objects.exists():
        return
    for code, name, order, color, pk in CATEGORIES:
        category = Category.objects.filter(code=code).first()
        if category is None:
            category = Category(code=code)
            if not Category.objects.filter(pk=pk).exists():
                category.pk = pk  # fixture 와 같은 pk 로 만들어 두면 나중에 loaddata 해도 같은 행을 덮어씀
        category.name, category.order, category.color = name, order, color
        category.save()


def backwards(apps, schema_editor):
    """이름·순서만 예전으로 (새 카테고리는 기록이 붙어 있을 수 있어 지우지 않음)"""
    Category = apps.get_model('ledger', 'Category')
    old = {'groceries': 1, 'eating_out': 2, 'delivery': 3, 'cafe': 4, 'transport': 5, 'telecom': 6,
           'subscription': 7, 'shopping': 8, 'culture': 9, 'etc': 10}
    for code, order in old.items():
        Category.objects.filter(code=code).update(order=order)
    Category.objects.filter(code='subscription').update(name='구독')


class Migration(migrations.Migration):
    dependencies = [('ledger', '0002_drop_removed_app_tables')]

    operations = [migrations.RunPython(forwards, backwards)]
