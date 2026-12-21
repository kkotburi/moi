from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0005_user_avatar'),
    ]

    operations = [
        migrations.AddField(
            model_name='user',
            name='token_used_at',
            field=models.DateTimeField(blank=True, editable=False, null=True, verbose_name='토큰을 마지막으로 쓴 때'),
        ),
    ]
