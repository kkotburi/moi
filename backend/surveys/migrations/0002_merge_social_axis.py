"""소비 MBTI를 4축 16유형에서 3축 8유형으로 줄입니다. (혼자 S ↔ 함께 T 축 제거)

이미 데이터가 있는 DB만 바꿉니다. 새 DB에서는 할 일이 없습니다.
- 'PVXS'처럼 S로 끝나는 유형은 코드만 'PVX'로 바꿔 남깁니다. (같은 행이라 결과·사용자 연결이 그대로)
- T로 끝나는 유형의 결과·사용자는 같은 앞 세 글자 유형으로 옮기고 지웁니다.
- 문항은 모두 지웁니다. 16유형 문항(12개)과 8유형 문항(18개)은 번호(pk)와 순서가 달라,
  남겨 두면 `loaddata survey`가 순서 중복으로 실패하거나 옛 문항이 섞여 남습니다.
  (결과의 answers 는 JSON 이라 문항을 지워도 결과는 그대로입니다.)
이름·설명·문항은 이후 `loaddata survey`가 채웁니다.
"""
from django.db import migrations


def merge_social_axis(apps, schema_editor):
    SpendingType = apps.get_model('surveys', 'SpendingType')
    SurveyResult = apps.get_model('surveys', 'SurveyResult')
    SurveyAxis = apps.get_model('surveys', 'SurveyAxis')
    SurveyQuestion = apps.get_model('surveys', 'SurveyQuestion')
    User = apps.get_model('accounts', 'User')

    old = [t for t in SpendingType.objects.all() if len(t.code) == 4 and t.code[3] in 'ST']
    old.sort(key=lambda t: t.code[3] != 'S')   # S 쪽을 먼저 처리해 남길 행으로 씀
    for t in old:
        new_code = t.code[:3]
        target = SpendingType.objects.filter(code=new_code).first()
        if target is None:
            t.code = new_code
            t.save(update_fields=['code'])
            continue
        SurveyResult.objects.filter(spending_type=t).update(spending_type=target)
        User.objects.filter(spending_type=t).update(spending_type=target)
        t.delete()

    SurveyAxis.objects.filter(left_letter='S', right_letter='T').delete()
    SurveyQuestion.objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('surveys', '0001_initial'),
        ('accounts', '0003_user_household_size'),
    ]

    operations = [
        migrations.RunPython(merge_social_axis, migrations.RunPython.noop),
    ]
