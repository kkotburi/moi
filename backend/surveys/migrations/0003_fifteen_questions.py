"""간이 검사 문항을 18개에서 15개로 줄입니다. (12/19 회의: 줄이되 50%가 나오지 않게)

이미 18문항이 들어 있는 DB만 바꿉니다. 문항이 없는 새 DB에서는 할 일이 없습니다.
- 축마다 뜻이 겹치는 문항을 하나씩 지우고, 남은 문항의 순서를 1부터 다시 매깁니다.
- 번호(pk)는 그대로라 `loaddata survey`를 다시 하지 않아도 되고, 다시 해도 같은 결과입니다.
- 지난 검사 결과는 그대로 둡니다. (결과의 answers 는 JSON 이라 문항과 연결되어 있지 않습니다.)
"""
from django.db import migrations

REMOVED = [
    '장을 보거나 쇼핑하러 갈 때 살 것을 먼저 정하고 간다',
    '최근 가장 만족한 지출을 떠올리면 물건보다 경험이 먼저 생각난다',
    '가격을 보기 전에 마음에 드는지부터 확인한다',
]


def drop_questions(apps, schema_editor):
    SurveyQuestion = apps.get_model('surveys', 'SurveyQuestion')
    deleted, _ = SurveyQuestion.objects.filter(content__in=REMOVED).delete()
    if not deleted:
        return
    # 앞에서부터 당기므로 order(중복 불가)가 겹치지 않음
    for order, question in enumerate(SurveyQuestion.objects.order_by('order'), start=1):
        if question.order != order:
            question.order = order
            question.save(update_fields=['order'])


class Migration(migrations.Migration):

    dependencies = [
        ('surveys', '0002_merge_social_axis'),
    ]

    operations = [
        migrations.RunPython(drop_questions, migrations.RunPython.noop),
    ]
