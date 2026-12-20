"""화면 확인용 샘플 데이터

    python manage.py load_sample          # 샘플 데이터 넣기 (이미 있으면 지우고 다시 만듦)
    python manage.py load_sample --clear  # 샘플 데이터만 지우기
    python manage.py load_sample --clear-data  # 외부 데이터 샘플만 지우기 (샘플 사용자·글은 그대로)

- 사용자·가계부·챌린지·게시글·시뮬레이션·MBTI 결과
- API 키가 없어도 화면을 볼 수 있도록 생필품 가격·착한가격 가게·가계동향·물가지수 예시 값
  (가격·통계는 실제 값이 아닌 예시입니다. 실제 데이터는 collect_data 로 받으세요)

샘플 계정 아이디·비밀번호는 README 의 '샘플 데이터' 절에 있습니다.
날짜는 실행한 날을 기준으로 만들어서, 언제 실행해도 '이번 달'·'최근 30일' 화면이 채워집니다.
"""
import random
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from challenges.logs import ledger_value
from challenges.models import Challenge, ChallengeComment, ChallengeLog, ChallengePost, Membership
from challenges.rules import rule_text
from community.models import Comment, Post
from ledger.models import Category, Expense
from prices.models import GoodPriceShop, Kind, PriceSummary, Product, ShopMenu
from simulations.models import Simulation, SimulationItem
from stats.models import HouseholdSpending, PriceIndex
from surveys.models import SpendingType, SurveyResult

User = get_user_model()

SAMPLE_PASSWORD = 'moi-sample-1234'
MAIN_USER = 'demo'
# (아이디, 닉네임, 소개, 가구원 수, 소비 MBTI)
USERS = [
    (MAIN_USER, '모이데모', '사회초년생, 한 달 30만 원 모으기 도전 중', 1, 'PVX'),
    ('sample_jiwon', '알뜰지원', '장보기 전에 냉장고 사진부터 찍어요', 2, 'PVO'),
    ('sample_minho', '커피끊는민호', '카페값만 줄여도 적금 하나', 1, 'IEX'),
    ('sample_seoyeon', '도시락서연', '점심 도시락 1년째', 1, 'PVX'),
    ('sample_junho', '배달졸업준호', '배달앱 지운 지 50일', 3, 'IEO'),
    ('sample_hana', '가계부요정', '매일 밤 10분 가계부', 2, 'PEX'),
]
SAMPLE_SOURCE = '샘플 데이터(예시 값, 실제 통계 아님)'
SAMPLE_SHOP_SUFFIX = ' (예시)'

# 카테고리별 지출 패턴: (며칠마다, 최소, 최대, 충동 확률, 내용 예시)
PATTERNS = {
    'groceries': (4, 12000, 58000, 0.15, ['마트 장보기', '편의점 생필품', '시장 채소', '쿠팡 생필품']),
    'eating_out': (2, 8000, 32000, 0.35, ['점심 김치찌개', '친구랑 저녁', '회사 앞 국밥', '파스타']),
    'delivery': (4, 17000, 31000, 0.7, ['치킨 배달', '떡볶이 배달', '야식 피자', '마라탕 배달']),
    'cafe': (1.6, 3500, 7200, 0.55, ['아메리카노', '라떼', '디저트', '편의점 간식']),
    'transport': (7, 12000, 25000, 0.0, ['교통카드 충전', '택시', '주유']),
    'shopping': (9, 18000, 89000, 0.55, ['옷', '화장품', '생활용품', '신발']),
    'culture': (10, 12000, 42000, 0.3, ['영화', '전시', '책', '보드게임 카페']),
    'etc': (14, 5000, 30000, 0.3, ['선물', '경조사', '병원']),
}
MONTHLY = [('telecom', 25, '휴대폰 요금', 55000), ('subscription', 3, 'OTT 구독', 13500), ('subscription', 17, '음악 스트리밍', 10900)]


class Command(BaseCommand):
    help = '화면 확인용 샘플 데이터를 넣습니다 (--clear 는 샘플만 지움)'

    def add_arguments(self, parser):
        parser.add_argument('--clear', action='store_true', help='샘플 데이터만 지우고 끝냅니다')
        parser.add_argument('--clear-data', action='store_true',
                            help='가격·가게·통계 샘플만 지웁니다 (collect_data 로 실제 데이터를 받은 뒤)')

    @transaction.atomic
    def handle(self, *args, **options):
        if options['clear_data']:
            counts = self.clear_data()
            self.stdout.write(self.style.SUCCESS(
                '외부 데이터 샘플을 지웠어요: ' + ', '.join(f'{label} {n}건' for label, n in counts.items())))
            return
        self.clear()
        if options['clear']:
            self.stdout.write(self.style.SUCCESS('샘플 데이터를 지웠어요.'))
            return
        if not Category.objects.exists() or not SpendingType.objects.exists():
            call_command('loaddata', 'categories', 'survey', verbosity=0)

        self.rng = random.Random(7)
        self.today = timezone.localdate()
        self.cats = {c.code: c for c in Category.objects.all()}
        users = self.make_users()
        self.make_expenses(users)
        challenges = self.make_challenges(users)
        challenges += self.make_rule_challenges(users)
        self.make_posts(users)
        self.make_simulations(users[MAIN_USER])
        self.make_prices()
        self.make_shops()
        self.make_stats()

        self.stdout.write(self.style.SUCCESS(
            f'샘플 데이터를 넣었어요: 사용자 {len(users)}명, 가계부 {Expense.objects.filter(user__in=users.values()).count()}건, '
            f'챌린지 {len(challenges)}개, 게시글 {Post.objects.filter(author__in=users.values()).count()}개, '
            f'상품 {Product.objects.filter(source_id__startswith="SAMPLE").count()}개, '
            f'가게 {GoodPriceShop.objects.filter(name__endswith=SAMPLE_SHOP_SUFFIX).count()}곳'
        ))
        self.stdout.write(f'로그인: 아이디 {MAIN_USER} (비밀번호는 README 의 샘플 데이터 절 참고)')

    # ------------------------------------------------------------------ 지우기
    def clear(self):
        # 사용자를 지우면 가계부·챌린지·글·댓글·시뮬레이션·MBTI 결과가 함께 지워짐
        User.objects.filter(username__in=[u[0] for u in USERS]).delete()
        self.clear_data()

    def clear_data(self):
        """가격·가게·통계 샘플만 지웁니다. 실제 수집 데이터와 샘플 사용자는 그대로 둡니다."""
        def deleted(queryset, model):
            return queryset.delete()[1].get(model._meta.label, 0)
        return {
            '상품': deleted(Product.objects.filter(source_id__startswith='SAMPLE'), Product),  # 가격 요약도 함께 지워짐
            '품목': deleted(Kind.objects.filter(code__startswith='SAMPLE', products__isnull=True), Kind),
            '가게': deleted(GoodPriceShop.objects.filter(name__endswith=SAMPLE_SHOP_SUFFIX), GoodPriceShop),
            '가계동향': deleted(HouseholdSpending.objects.filter(source=SAMPLE_SOURCE), HouseholdSpending),
            '물가지수': deleted(PriceIndex.objects.filter(item_code__startswith='SAMPLE'), PriceIndex),
        }

    # ------------------------------------------------------------------ 도우미
    def at(self, days_ago, hour=None):
        """며칠 전의 시각 (created_at 을 과거로 돌릴 때)"""
        hour = self.rng.randint(8, 22) if hour is None else hour
        moment = datetime.combine(self.today - timedelta(days=days_ago), time(hour, self.rng.randint(0, 59)))
        return timezone.make_aware(moment)

    def month_start(self, months_ago):
        """이번 달 1일에서 months_ago 달 전의 1일"""
        month = self.today.replace(day=1)
        for _ in range(months_ago):
            month = (month - timedelta(days=1)).replace(day=1)
        return month

    def backdate(self, obj, days_ago, hour=None):
        when = self.at(days_ago, hour)
        fields = {'created_at': when}
        if hasattr(obj, 'updated_at'):
            fields['updated_at'] = when  # 같아야 화면에 '수정됨'이 안 붙음
        type(obj).objects.filter(pk=obj.pk).update(**fields)
        return when

    # ------------------------------------------------------------------ 사용자
    def make_users(self):
        users = {}
        for username, nickname, bio, size, code in USERS:
            user = User.objects.create_user(
                username=username, password=SAMPLE_PASSWORD, nickname=nickname, bio=bio, household_size=size,
            )
            spending_type = SpendingType.objects.filter(code=code).first()
            if spending_type:
                SurveyResult.objects.create(
                    user=user, spending_type=spending_type, source=SurveyResult.SOURCE_QUIZ,
                    answers={}, axis_scores={},
                )
                user.spending_type = spending_type
                user.save(update_fields=['spending_type'])
            users[username] = user
        main = users[MAIN_USER]
        others = [u for name, u in users.items() if name != MAIN_USER]
        main.followings.add(*others[:3])
        for other in others:
            other.followings.add(main)
            other.followings.add(*self.rng.sample(others, 2))
        return users

    # ------------------------------------------------------------------ 가계부
    def make_expenses(self, users):
        rows = []
        for username, user in users.items():
            days = 120 if username == MAIN_USER else 45
            scale = 1.0 if username == MAIN_USER else self.rng.uniform(0.6, 1.3)
            for code, (every, low, high, impulse, titles) in PATTERNS.items():
                day = self.rng.uniform(0, every)
                while day < days:
                    amount = round(self.rng.randint(low, high) * scale, -2)
                    rows.append(Expense(
                        user=user, category=self.cats[code], title=self.rng.choice(titles),
                        amount=max(int(amount), 1000), spent_on=self.today - timedelta(days=int(day)),
                        is_planned=self.rng.random() >= impulse,
                    ))
                    day += self.rng.uniform(every * 0.5, every * 1.5)
            for code, day_of_month, title, amount in MONTHLY:
                for months_ago in range(days // 30 + 2):
                    spent_on = self.month_start(months_ago).replace(day=day_of_month)
                    if self.today - timedelta(days=days) <= spent_on <= self.today:
                        rows.append(Expense(user=user, category=self.cats[code], title=title,
                                            amount=amount, spent_on=spent_on, is_planned=True))
        Expense.objects.bulk_create(rows)

    # ------------------------------------------------------------------ 챌린지
    def make_challenges(self, users):
        u = users
        # (만든 사람, 제목, 카테고리, 무엇을, 설명, 시작(오늘 기준 일), 기간, 목표 금액, 목표 설명, 정원, 멤버, 좋아요 수)
        specs = [
            ('sample_minho', '2주 카페 3만 원으로 살기', 'cafe', '카페 음료 구매 줄이기',
             '매일 카페 지출을 인증해요.\n텀블러를 쓰거나 집에서 내려 마시면 칭찬 댓글!', -6, 14, 30000, '2주 동안 3만 원 이하', 10,
             [MAIN_USER, 'sample_seoyeon', 'sample_hana', 'sample_jiwon'], 5),
            ('sample_junho', '배달앱 없이 한 달', 'delivery', '배달 주문하지 않기',
             '배달앱을 지우고 한 달 버티기. 직접 요리한 사진으로 인증해요.', -10, 30, 0, '배달 0회', None,
             ['sample_minho', 'sample_seoyeon'], 4),
            ('sample_seoyeon', '점심 도시락 챌린지', 'eating_out', '점심 외식 대신 도시락',
             '주 3회 이상 도시락을 싸서 인증해요. 반찬 레시피 공유 환영!', -3, 21, 60000, '3주 외식비 6만 원 이하', 8,
             ['sample_hana', 'sample_jiwon'], 3),
            ('sample_jiwon', '장보기 예산 지키기', 'groceries', '장보기 전 목록 쓰고 예산 안에서 사기',
             '장보기 전에 목록과 예산을 올리고, 영수증으로 인증해요.', 4, 28, 200000, '4주 장보기 20만 원', 12,
             [MAIN_USER], 2),
            (MAIN_USER, '구독 서비스 정리하기', 'subscription', '안 쓰는 구독 해지',
             '안 쓰는 구독을 하나씩 해지하고 아낀 금액을 공유해요.', -40, 30, 20000, '월 구독료 2만 원 이하', 6,
             ['sample_hana', 'sample_minho'], 6),
            ('sample_hana', '무지출 데이 주 2회', None, '하루 지출 0원 만들기',
             '일주일에 이틀은 한 푼도 쓰지 않기. 무지출 데이에 한 일을 공유해요.', 1, 14, 0, '주 2회 무지출', None,
             ['sample_jiwon', 'sample_junho'], 3),
        ]
        challenges = []
        for creator, title, cat, what, desc, start, days, amount, text, cap, members, likes in specs:
            start_on = self.today + timedelta(days=start)
            challenge = Challenge.objects.create(
                creator=u[creator], title=title, category=self.cats.get(cat) if cat else None, what=what,
                description=desc, start_on=start_on, end_on=start_on + timedelta(days=days - 1),
                target_amount=amount or None, target_text=text, max_members=cap,
            )
            self.backdate(challenge, max(-start, 0) + self.rng.randint(2, 6))
            for name in [creator, *members]:
                Membership.objects.create(challenge=challenge, user=u[name])
            challenge.like_users.add(*self.rng.sample(list(u.values()), min(likes, len(u))))
            challenges.append(challenge)

        posts = {
            '2주 카페 3만 원으로 살기': [
                ('sample_minho', '1일차 인증', '오늘은 텀블러에 집에서 내린 커피를 담아 왔어요. 지출 0원!', 'related', '카페 지출을 줄인 인증 글이에요.'),
                (MAIN_USER, '3일차, 편의점 커피로 타협', '회의가 많아서 편의점 커피 1,500원. 지금까지 누적 4,700원 썼어요.', 'related', '카페 음료 지출 기록이라 챌린지와 관련 있어요.'),
                ('sample_hana', '캡슐 커피 머신 고민 중', '카페 대신 캡슐 머신을 살까 고민돼요. 한 잔에 700원 정도라네요.', 'related', '카페 지출을 줄이는 방법을 다뤄요.'),
                ('sample_seoyeon', '5일차 인증', '오늘도 무사히! 디저트 유혹을 이겨냈어요.', 'unknown', ''),
            ],
            '배달앱 없이 한 달': [
                ('sample_junho', '10일차, 김치볶음밥', '배달 생각날 때마다 냉동밥으로 볶음밥. 한 끼 1,500원 정도예요.', 'related', '배달 대신 직접 요리한 인증이에요.'),
                ('sample_minho', '야식 참기 성공', '밤 11시에 치킨 생각이 났지만 참았어요.', 'related', '배달 주문을 참은 기록이에요.'),
            ],
            '점심 도시락 챌린지': [
                ('sample_seoyeon', '이번 주 반찬 3종', '멸치볶음, 계란말이, 시금치 무침. 재료비 9천 원으로 5일 먹어요.', 'related', '도시락 준비와 비용을 공유해요.'),
            ],
            '구독 서비스 정리하기': [
                (MAIN_USER, '구독 목록 정리', 'OTT 두 개, 음악, 클라우드까지 월 4만 원이 넘었어요. 하나씩 줄여 볼게요.', 'related', '구독 지출 정리에 관한 글이에요.'),
                ('sample_hana', 'OTT 하나 해지!', '안 보던 OTT 해지해서 월 9,500원 아꼈어요.', 'related', '구독 해지로 아낀 금액을 공유해요.'),
            ],
        }
        comments = ['좋아요! 저도 따라 해 볼게요', '대단해요 👏', '저는 어제 실패했어요 ㅠㅠ 내일 다시!', '꿀팁 감사합니다', '같이 힘내요!']
        for challenge in challenges:
            items = posts.get(challenge.title, [])
            for i, (author, title, content, relevance, reason) in enumerate(items):
                post = ChallengePost.objects.create(
                    challenge=challenge, author=u[author], title=title, content=content,
                    relevance=relevance, relevance_reason=reason or 'AI 서버에 연결하지 못해 판단을 보류했어요.',
                )
                ended_ago = max((self.today - challenge.end_on).days, 0)  # 끝난 챌린지는 기간 안의 날짜로
                days_ago = ended_ago + len(items) - i
                self.backdate(post, days_ago)
                for name in self.rng.sample([n for n in u if n != author], self.rng.randint(0, 3)):
                    comment = ChallengeComment.objects.create(post=post, author=u[name], content=self.rng.choice(comments))
                    ChallengeComment.objects.filter(pk=comment.pk).update(created_at=self.at(max(days_ago - 1, 0)))
        return challenges

    def make_rule_challenges(self, users):
        """성공 캘린더가 있는 규칙 모임 3개와 멤버별 일일 기록 (기록값은 각자의 가계부에서 계산)"""
        u = users
        # (만든 사람, 제목, 카테고리, 규칙, 목표값, 시작(오늘 기준 일), 기간, 정원, 멤버)
        specs = [
            ('sample_minho', '3천 원 커피 탐험대', 'cafe', 'max_unit_price', 3000, -9, 14, 10,
             [MAIN_USER, 'sample_hana', 'sample_jiwon']),
            ('sample_junho', '배달 없는 날 2주', 'delivery', 'max_count', 0, -5, 14, 8,
             ['sample_minho', 'sample_seoyeon']),
            ('sample_seoyeon', '점심 만 원 클럽', 'eating_out', 'max_daily_amount', 10000, -12, 30, 12,
             [MAIN_USER, 'sample_hana']),
        ]
        challenges, logs = [], []
        for creator, title, cat, rule_type, value, start, days, cap, members in specs:
            start_on = self.today + timedelta(days=start)
            text = rule_text(self.cats[cat].name, rule_type, value)
            challenge = Challenge.objects.create(
                creator=u[creator], title=title, category=self.cats[cat], what=text, target_text=text,
                description=f'매일 성공 캘린더에 기록해요. 목표: {text}', start_on=start_on,
                end_on=start_on + timedelta(days=days - 1), max_members=cap, rule_type=rule_type, rule_value=value,
            )
            self.backdate(challenge, -start + 1)
            for name in [creator, *members]:
                Membership.objects.create(challenge=challenge, user=u[name], joined_at=self.at(-start, 9))
                for offset in range(-start + 1):  # 시작일 ~ 오늘, 가끔 기록을 빠뜨림
                    day = start_on + timedelta(days=offset)
                    if day > self.today or self.rng.random() < 0.15:
                        continue
                    logs.append(ChallengeLog(challenge=challenge, user=u[name], date=day,
                                             value=ledger_value(challenge, u[name], day)['value']))
            challenge.like_users.add(*self.rng.sample(list(u.values()), 3))
            challenges.append(challenge)
        ChallengeLog.objects.bulk_create(logs)
        return challenges

    # ------------------------------------------------------------------ 커뮤니티
    def make_posts(self, users):
        specs = [
            ('sample_jiwon', '장보기 전에 냉장고 사진 찍기 추천해요', '마트에서 "집에 있었나?" 고민할 때 사진을 보면 돼요.\n중복 구매가 확 줄어서 한 달에 3만 원은 아낀 것 같아요.', 12, 2),
            ('sample_hana', '가계부 3개월 써 보니 보이는 것들', '1. 카페·간식이 생각보다 커요\n2. 충동 소비는 주로 금요일 밤\n3. 고정비(구독·통신)부터 줄이는 게 제일 쉬워요', 9, 4),
            ('sample_minho', '카페 대신 캡슐 커피, 1년 계산해 봤어요', '하루 한 잔 기준 카페 4,500원 vs 캡슐 700원.\n1년이면 약 138만 원 차이네요. 머신값 빼도 이득!', 7, 6),
            (MAIN_USER, '사회초년생 첫 적금 추천 받아요', '월 30만 원씩 넣으려고 하는데 다들 어떻게 시작하셨나요?\n먼저 지출부터 줄이는 중이에요.', 5, 1),
            ('sample_seoyeon', '도시락 반찬 일주일 9천 원 레시피', '멸치볶음, 계란말이, 시금치 무침, 어묵볶음.\n주말에 1시간 투자하면 평일 점심 해결!', 8, 9),
            ('sample_junho', '배달앱 지운 지 50일 후기', '처음 2주가 제일 힘들었어요. 지금은 배달비 아까워서 못 시키겠어요.\n한 달 배달비가 15만 원 → 0원.', 11, 12),
            ('sample_hana', '착한가격업소 가 보신 분?', '동네 착한가격 식당에서 김치찌개 6천 원에 먹었어요. 맛도 좋았어요!', 3, 15),
            ('sample_jiwon', '편의점 1+1 진짜 이득일까?', '단가를 따져 보니 마트 묶음이 더 싼 경우가 많더라고요. 생필품 가격 비교 메뉴 꼭 써 보세요.', 4, 20),
        ]
        comments = ['오 좋은 팁이네요!', '저도 해 볼게요', '공감해요 ㅎㅎ', '저장해 둡니다', '덕분에 동기부여 됐어요', '혹시 더 자세히 알려 주실 수 있나요?']
        everyone = list(users.values())
        for author, title, content, likes, days_ago in specs:
            post = Post.objects.create(author=users[author], title=title, content=content)
            when = self.at(days_ago)
            Post.objects.filter(pk=post.pk).update(created_at=when, updated_at=when)
            post.like_users.add(*self.rng.sample(everyone, min(likes, len(everyone))))
            for user in self.rng.sample([x for x in everyone if x.username != author], self.rng.randint(1, 4)):
                comment = Comment.objects.create(post=post, author=user, content=self.rng.choice(comments))
                Comment.objects.filter(pk=comment.pk).update(created_at=self.at(max(days_ago - 1, 0)))

    # ------------------------------------------------------------------ 시뮬레이션
    def make_simulations(self, user):
        start, end = self.today - timedelta(days=29), self.today
        for title, cuts in [('카페·배달 줄이기', {'cafe': 0.5, 'delivery': 0.6}), ('외식 20% 줄이기', {'eating_out': 0.2})]:
            simulation = Simulation.objects.create(user=user, title=title, start_on=start, end_on=end)
            for code, rate in cuts.items():
                past = sum(user.expenses.filter(category__code=code, spent_on__range=(start, end)).values_list('amount', flat=True))
                if past:
                    SimulationItem.objects.create(simulation=simulation, category=self.cats[code],
                                                  past_amount=past, target_amount=round(past * (1 - rate), -2))

    # ------------------------------------------------------------------ 생필품 가격 (예시 값)
    def make_prices(self):
        kinds = {code: Kind.objects.get_or_create(code=f'SAMPLE-{code}', defaults={'name': name})[0]
                 for code, name in [('ramen', '라면'), ('milk', '우유'), ('water', '생수'), ('tissue', '화장지'),
                                    ('detergent', '세제'), ('egg', '계란'), ('rice', '쌀'), ('coffee', '커피믹스')]}
        # (종류, 상품명, 제조사 표시, 용량, 단위, 대형마트 기준 가격)
        products = [
            ('ramen', '얼큰라면 5개입', 600, 'g', 4480), ('ramen', '얼큰라면 컵 6개입', 390, 'g', 6900),
            ('ramen', '짜장라면 4개입', 560, 'g', 4980),
            ('milk', '흰우유 1L', 1000, 'ml', 2980), ('milk', '흰우유 900ml 2입', 1800, 'ml', 5280),
            ('milk', '저지방 우유 1.8L', 1800, 'ml', 4990),
            ('water', '생수 2L 6입', 12000, 'ml', 5280), ('water', '생수 500ml 20입', 10000, 'ml', 7900),
            ('tissue', '3겹 화장지 30롤', 30, 'ea', 18900), ('tissue', '2겹 화장지 24롤', 24, 'ea', 12900),
            ('detergent', '액체세제 3L', 3000, 'ml', 11900), ('detergent', '액체세제 리필 2.1L', 2100, 'ml', 7480),
            ('egg', '특란 30구', 30, 'ea', 8990), ('egg', '대란 15구', 15, 'ea', 5280),
            ('rice', '쌀 10kg', 10000, 'g', 32900), ('rice', '쌀 4kg', 4000, 'g', 15900),
            ('coffee', '커피믹스 100개입', 1180, 'g', 14900), ('coffee', '커피믹스 50개입', 590, 'g', 8480),
        ]
        markup = {'mart': 1.0, 'ssm': 1.06, 'convenience': 1.28, 'market': 0.96, 'department': 1.14}
        last_friday = self.today - timedelta(days=(self.today.weekday() - 4) % 7)
        dates = [last_friday - timedelta(days=14 * i) for i in range(6)]
        summaries = []
        for i, (kind, name, volume, unit, base) in enumerate(products, start=1):
            product = Product.objects.create(source_id=f'SAMPLE{i:03d}', name=name, kind=kinds[kind],
                                             maker='예시 상품', volume=volume, unit=unit)
            for n, day in enumerate(sorted(dates)):
                drift = 1 + 0.012 * n + self.rng.uniform(-0.02, 0.02)  # 조사일마다 조금씩 오름
                for store, rate in markup.items():
                    if store == 'department' and self.rng.random() < 0.4:
                        continue
                    median = round(base * rate * drift, -1)
                    summaries.append(PriceSummary(
                        product=product, store_type=store, surveyed_on=day,
                        min_price=round(median * 0.9, -1), median_price=median, max_price=round(median * 1.15, -1),
                        sale_min_price=round(median * 0.8, -1) if self.rng.random() < 0.3 else None,
                        store_count=self.rng.randint(5, 40),
                    ))
        PriceSummary.objects.bulk_create(summaries)

    # ------------------------------------------------------------------ 착한가격 가게 (예시 값)
    def make_shops(self):
        # 가게 화면의 기본 지역(대구·경북)을 많이 넣음
        areas = [('대구광역시', '중구'), ('대구광역시', '수성구'), ('대구광역시', '북구'), ('경상북도', '구미시'),
                 ('경상북도', '포항시'), ('경상북도', '경산시'), ('서울특별시', '마포구'), ('부산광역시', '부산진구')]
        types = {
            '한식': [('김치찌개', 6000, 8000), ('된장찌개', 6000, 7500), ('제육볶음', 7000, 9000), ('비빔밥', 6000, 8000)],
            '중식': [('짜장면', 5000, 6500), ('짬뽕', 6000, 7500), ('볶음밥', 6000, 7500)],
            '분식': [('김밥', 2500, 3500), ('떡볶이', 3500, 5000), ('라면', 3500, 4500)],
            '경양식·일식': [('돈가스', 7000, 9000), ('우동', 5500, 7000)],
            '이·미용': [('커트', 8000, 12000), ('염색', 20000, 30000)],
            '세탁': [('와이셔츠', 1500, 2500), ('정장 한 벌', 6000, 8000)],
        }
        names = ['정다운', '행복', '엄마손', '골목', '시장', '든든', '착한', '한결']
        menus = []
        base_date = self.today.replace(day=1)
        for i in range(40):
            sido, sigungu = areas[i % len(areas)]
            business = list(types)[i % len(types)]
            label = {'한식': '식당', '중식': '반점', '분식': '분식', '경양식·일식': '돈가스', '이·미용': '미용실', '세탁': '세탁소'}[business]
            shop = GoodPriceShop.objects.create(
                name=f'{names[i % len(names)]} {label}{SAMPLE_SHOP_SUFFIX}', sido=sido, sigungu=sigungu,
                business_type=business, address=f'{sido} {sigungu} 예시로 {i + 1}', base_date=base_date,
            )
            for order, (menu, low, high) in enumerate(self.rng.sample(types[business], min(3, len(types[business]))), start=1):
                menus.append(ShopMenu(shop=shop, name=menu, price=round(self.rng.randint(low, high), -2), order=order))
        ShopMenu.objects.bulk_create(menus)

    # ------------------------------------------------------------------ 가계동향·물가지수 (예시 값)
    def make_stats(self):
        # 월평균 지출(원) 예시: 1인, 2인, 3인 가구
        household = {
            '음식·숙박': (380000, 520000, 650000),
            '식료품·비주류음료': (230000, 400000, 560000),
            '가정용품·가사서비스': (60000, 110000, 150000),
            '교통': (190000, 330000, 420000),
            '통신': (90000, 140000, 180000),
            '오락·문화': (150000, 210000, 280000),
        }
        year = self.today.year - 1
        rows = []
        for i, (name, amounts) in enumerate(household.items()):
            for size, amount in enumerate(amounts, start=1):
                rows.append(HouseholdSpending(year=year, household_size=size, item_code=f'SAMPLE{i}',
                                              item_name=name, monthly_amount=amount, source=SAMPLE_SOURCE))
        HouseholdSpending.objects.bulk_create(rows)

        # 연간 상승률 예시
        indexes = [('총지수', 0.022), ('식료품 및 비주류음료', 0.034), ('음식 및 숙박', 0.031),
                   ('가정용품 및 가사서비스', 0.012), ('교통', 0.008), ('통신', -0.004), ('오락 및 문화', 0.018)]
        months = [self.month_start(back) for back in range(25, 0, -1)]  # 지난달까지 25개월
        points = []
        for i, (name, yearly) in enumerate(indexes):
            value = 110.0
            for month in months:
                value *= (1 + yearly) ** (1 / 12) * (1 + self.rng.uniform(-0.002, 0.002))
                points.append(PriceIndex(item_code=f'SAMPLE{i}', item_name=name, year_month=month,
                                         value=Decimal(f'{value:.2f}')))
        PriceIndex.objects.bulk_create(points)
