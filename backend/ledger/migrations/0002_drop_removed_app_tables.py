from django.db import migrations


class Migration(migrations.Migration):
    """없앤 앱(community, simulations)의 테이블 정리

    테이블이 남아 있으면 예전 글·시뮬레이션이 있는 사용자를 지울 때 외래키 오류가 납니다.
    새 DB 에는 이 테이블이 없으므로 아무 일도 하지 않습니다. 지운 글·시뮬레이션은 되돌릴 수 없습니다.
    """
    dependencies = [('ledger', '0001_initial')]

    operations = [
        migrations.RunSQL(f'DROP TABLE IF EXISTS {table}', migrations.RunSQL.noop)
        for table in (  # 다른 테이블을 가리키는 쪽부터
            'community_comment', 'community_post_like_users', 'community_post',
            'simulations_simulationitem', 'simulations_simulation',
        )
    ]
