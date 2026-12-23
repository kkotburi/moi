from django.db import models


class Kind(models.Model):
    """품목 (참가격 상품 소분류). 같은 품목끼리 가격을 비교합니다."""
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=50)

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name


class Product(models.Model):
    """참가격 상품"""
    UNIT_CHOICES = [('g', 'g'), ('ml', 'ml'), ('ea', '개')]

    source_id = models.CharField(max_length=20, unique=True, help_text='참가격 상품 번호(goodId)')
    name = models.CharField(max_length=150)
    kind = models.ForeignKey(Kind, on_delete=models.PROTECT, related_name='products')
    maker = models.CharField(max_length=50, blank=True)
    volume = models.FloatField(null=True, blank=True, help_text='총 용량 (g, ml 로 환산)')
    unit = models.CharField(max_length=3, choices=UNIT_CHOICES, blank=True)

    class Meta:
        ordering = ('name',)

    def __str__(self):
        return self.name


class PriceSummary(models.Model):
    """상품 × 매장 종류 × 조사일 가격 요약 (매장별 가격은 StoreProductPrice)"""
    STORE_TYPES = [
        ('mart', '대형마트'),
        ('ssm', '기업형 슈퍼'),
        ('convenience', '편의점'),
        ('market', '전통시장'),
        ('department', '백화점'),
    ]

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='summaries')
    store_type = models.CharField(max_length=12, choices=STORE_TYPES)
    surveyed_on = models.DateField()
    min_price = models.PositiveIntegerField()
    median_price = models.PositiveIntegerField()
    max_price = models.PositiveIntegerField()
    sale_min_price = models.PositiveIntegerField(null=True, blank=True, help_text='할인·1+1 매장 중 최저가')
    store_count = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ('-surveyed_on', 'store_type')
        constraints = [
            models.UniqueConstraint(fields=['product', 'store_type', 'surveyed_on'], name='unique_price_summary'),
        ]


class Store(models.Model):
    """참가격 조사 판매점. 시도·시군구는 착한가격업소와 같은 이름으로 저장 (regions.py)"""
    source_id = models.CharField(max_length=20, unique=True, help_text='참가격 판매점 번호(entpId)')
    name = models.CharField(max_length=100)
    store_type = models.CharField(max_length=12, choices=PriceSummary.STORE_TYPES)
    address = models.CharField(max_length=200, blank=True)
    sido = models.CharField(max_length=20, blank=True, db_index=True)
    sigungu = models.CharField(max_length=30, blank=True, db_index=True)
    is_physical = models.BooleanField(default=True, help_text='본사 주소처럼 찾아갈 수 없는 곳이면 False (주변 추천에서 뺌)')
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        ordering = ('sido', 'sigungu', 'name')
        indexes = [models.Index(fields=['latitude', 'longitude'], name='store_location')]

    def __str__(self):
        return self.name


class StoreProductPrice(models.Model):
    """판매점 × 상품 × 조사일 가격. 하루에 약 11만 건이라 상품마다 최근 조사일 몇 번만 남김 (fetch_prices)"""
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name='prices')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='store_prices')
    surveyed_on = models.DateField()
    price = models.PositiveIntegerField()
    is_sale = models.BooleanField(default=False)
    is_plus_one = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['store', 'product', 'surveyed_on'], name='unique_store_product_price'),
        ]
        indexes = [models.Index(fields=['product', 'surveyed_on'], name='store_price_product_day')]


class GoodPriceShop(models.Model):
    """착한가격업소 (행정안전부)"""
    name = models.CharField(max_length=100)
    sido = models.CharField(max_length=20, db_index=True)
    sigungu = models.CharField(max_length=30, db_index=True)
    business_type = models.CharField(max_length=30, db_index=True)
    address = models.CharField(max_length=200)
    base_date = models.DateField()
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        ordering = ('sido', 'sigungu', 'name')
        constraints = [models.UniqueConstraint(fields=['name', 'address'], name='unique_shop')]
        indexes = [models.Index(fields=['latitude', 'longitude'], name='good_price_shop_location')]

    def __str__(self):
        return self.name


class ShopMenu(models.Model):
    shop = models.ForeignKey(GoodPriceShop, on_delete=models.CASCADE, related_name='menus')
    name = models.CharField(max_length=50)
    price = models.PositiveIntegerField()
    order = models.PositiveSmallIntegerField(help_text='원본 메뉴 순서 (1번 = 대표 메뉴)')

    class Meta:
        ordering = ('order',)
