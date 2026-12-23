from django.db import migrations

# fixtures/categories.json 과 같게 유지
EDUCATION = {'name': '교육', 'order': 12, 'color': '#FFB74D'}
PK = 14


def forwards(apps, schema_editor):
    """교육 카테고리 추가 (12/23, 13종 → 14종): 의료·병원 다음에 넣고 문화·여가, 기타를 한 칸씩 뒤로

    카테고리가 아직 없는 새 DB 는 그대로 둡니다 (loaddata categories 가 넣음).
    """
    Category = apps.get_model('ledger', 'Category')
    if not Category.objects.exists():
        return
    category = Category.objects.filter(code='education').first()
    if category is None:
        category = Category(code='education')
        if not Category.objects.filter(pk=PK).exists():
            category.pk = PK  # fixture 와 같은 pk 로 만들어 두면 나중에 loaddata 해도 같은 행을 덮어씀
    for field, value in EDUCATION.items():
        setattr(category, field, value)
    category.save()
    for code, order in (('culture', 13), ('etc', 14)):
        Category.objects.filter(code=code).update(order=order)


def backwards(apps, schema_editor):
    """순서만 예전으로 (교육은 기록이 붙어 있을 수 있어 지우지 않음)"""
    Category = apps.get_model('ledger', 'Category')
    for code, order in (('culture', 12), ('etc', 13), ('education', 14)):
        Category.objects.filter(code=code).update(order=order)


class Migration(migrations.Migration):
    dependencies = [('ledger', '0003_thirteen_categories')]

    operations = [migrations.RunPython(forwards, backwards)]
