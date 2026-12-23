# 모이(moi) ERD

`develop` 커밋 `e638b4a`(2026-12-23)의 Django 모델에서 추출했다. 컬럼 설명과 코드값은 [데이터 정의서](../명세서_v3/데이터_정의서_v3.md)에 있다.

- 테이블 27개(M:N 연결 테이블 3개 포함), FK 29개. Django 기본 테이블(권한·세션·토큰·allauth)은 생략했다.
- 그림은 `ERD.png`(전체 한 장), dbdiagram.io용 코드는 `ERD.dbml`이다.
- 표기: PK 기본키, FK 외래키, UK 고유. `|o`는 FK가 null일 수 있다는 뜻이다. 선의 글자는 FK 컬럼이다.

![ERD](ERD.png)

## 1. 전체 관계

```mermaid
erDiagram
    accounts_user ||--o{ accounts_user_followings : "from_user_id"
    accounts_user ||--o{ accounts_user_followings : "to_user_id"
    surveys_spendingtype |o--o{ accounts_user : "spending_type_id"
    surveys_surveyaxis ||--o{ surveys_surveyquestion : "axis_id"
    accounts_user ||--o{ surveys_surveyresult : "user_id"
    surveys_spendingtype ||--o{ surveys_surveyresult : "spending_type_id"
    accounts_user ||--o{ ledger_expense : "user_id"
    ledger_category ||--o{ ledger_expense : "category_id"
    challenges_challenge ||--o{ challenges_challenge_like_users : "challenge_id"
    accounts_user ||--o{ challenges_challenge_like_users : "user_id"
    accounts_user ||--o{ challenges_challenge : "creator_id"
    ledger_category |o--o{ challenges_challenge : "category_id"
    challenges_challenge ||--o{ challenges_membership : "challenge_id"
    accounts_user ||--o{ challenges_membership : "user_id"
    challenges_challengepost ||--o{ challenges_challengepost_like_users : "challengepost_id"
    accounts_user ||--o{ challenges_challengepost_like_users : "user_id"
    challenges_challenge ||--o{ challenges_challengepost : "challenge_id"
    accounts_user ||--o{ challenges_challengepost : "author_id"
    challenges_challengepost ||--o{ challenges_challengecomment : "post_id"
    accounts_user ||--o{ challenges_challengecomment : "author_id"
    challenges_challenge ||--o{ challenges_challengelog : "challenge_id"
    accounts_user ||--o{ challenges_challengelog : "user_id"
    challenges_challengepost ||--o{ challenges_challengepostimage : "post_id"
    prices_kind ||--o{ prices_product : "kind_id"
    prices_product ||--o{ prices_pricesummary : "product_id"
    prices_store ||--o{ prices_storeproductprice : "store_id"
    prices_product ||--o{ prices_storeproductprice : "product_id"
    prices_goodpriceshop ||--o{ prices_shopmenu : "shop_id"
    accounts_user ||--o{ coach_agentrun : "user_id"
    stats_householdspending
    stats_priceindex
    coach_embedding
```

- `coach_embedding`은 `source_type` + `source_id`로 `challenges_challengepost`를 가리킨다. 글 종류가 늘 수 있는 다형 참조라 FK가 없고, 지워진 글의 벡터는 다음 검색 때 정리한다.
- `stats_*`는 공공 통계 원본이라 FK가 없다. 카테고리와는 `stats/mapping.py`에서 이름으로 묶는다.

## 2. 영역 A: 회원·가계부·소비 MBTI

```mermaid
erDiagram
    accounts_user ||--o{ accounts_user_followings : "from_user_id"
    accounts_user ||--o{ accounts_user_followings : "to_user_id"
    surveys_spendingtype |o--o{ accounts_user : "spending_type_id"
    surveys_surveyaxis ||--o{ surveys_surveyquestion : "axis_id"
    accounts_user ||--o{ surveys_surveyresult : "user_id"
    surveys_spendingtype ||--o{ surveys_surveyresult : "spending_type_id"
    accounts_user ||--o{ ledger_expense : "user_id"
    ledger_category ||--o{ ledger_expense : "category_id"
    accounts_user_followings {
        bigint id PK
        bigint from_user_id FK
        bigint to_user_id FK
    }
    accounts_user {
        bigint id PK
        varchar password
        datetime last_login "null"
        boolean is_superuser
        varchar username UK
        varchar first_name
        varchar last_name
        varchar email
        boolean is_staff
        boolean is_active
        datetime date_joined
        varchar nickname UK "null"
        varchar bio
        smallint household_size
        bigint spending_type_id FK "null"
        json fixed_cost_codes "null"
        varchar avatar
        datetime token_used_at "null"
    }
    surveys_spendingtype {
        bigint id PK
        varchar code UK
        varchar name
        varchar summary
        text description
    }
    surveys_surveyaxis {
        bigint id PK
        smallint order UK
        varchar name
        varchar left_letter
        varchar right_letter
        varchar left_label
        varchar right_label
    }
    surveys_surveyquestion {
        bigint id PK
        bigint axis_id FK
        smallint order UK
        varchar content
        varchar agree_letter
    }
    surveys_surveyresult {
        bigint id PK
        bigint user_id FK
        bigint spending_type_id FK
        varchar source
        json answers "null"
        json axis_scores "null"
        text reason
        date period_start "null"
        date period_end "null"
        datetime created_at
    }
    ledger_category {
        bigint id PK
        varchar code UK
        varchar name
        smallint order
        varchar color
    }
    ledger_expense {
        bigint id PK
        bigint user_id FK
        bigint category_id FK
        varchar title
        int amount
        date spent_on
        boolean is_planned
        varchar memo
        datetime created_at
        datetime updated_at
    }
```

## 3. 영역 B: 챌린지·AI

```mermaid
erDiagram
    challenges_challenge ||--o{ challenges_challenge_like_users : "challenge_id"
    accounts_user ||--o{ challenges_challenge_like_users : "user_id"
    accounts_user ||--o{ challenges_challenge : "creator_id"
    ledger_category |o--o{ challenges_challenge : "category_id"
    challenges_challenge ||--o{ challenges_membership : "challenge_id"
    accounts_user ||--o{ challenges_membership : "user_id"
    challenges_challengepost ||--o{ challenges_challengepost_like_users : "challengepost_id"
    accounts_user ||--o{ challenges_challengepost_like_users : "user_id"
    challenges_challenge ||--o{ challenges_challengepost : "challenge_id"
    accounts_user ||--o{ challenges_challengepost : "author_id"
    challenges_challengepost ||--o{ challenges_challengecomment : "post_id"
    accounts_user ||--o{ challenges_challengecomment : "author_id"
    challenges_challenge ||--o{ challenges_challengelog : "challenge_id"
    accounts_user ||--o{ challenges_challengelog : "user_id"
    challenges_challengepost ||--o{ challenges_challengepostimage : "post_id"
    accounts_user ||--o{ coach_agentrun : "user_id"
    challenges_challenge_like_users {
        bigint id PK
        bigint challenge_id FK
        bigint user_id FK
    }
    challenges_challenge {
        bigint id PK
        bigint creator_id FK
        varchar title
        bigint category_id FK "null"
        varchar what
        text description
        date start_on
        date end_on
        int target_amount "null"
        varchar target_text
        smallint target_count "null"
        varchar target_count_unit
        smallint max_members "null"
        boolean is_recruiting
        boolean is_solo
        varchar rule_type
        int rule_value "null"
        datetime created_at
        datetime updated_at
    }
    challenges_membership {
        bigint id PK
        bigint challenge_id FK
        bigint user_id FK
        datetime joined_at
        datetime left_at "null"
    }
    challenges_challengepost_like_users {
        bigint id PK
        bigint challengepost_id FK
        bigint user_id FK
    }
    challenges_challengepost {
        bigint id PK
        bigint challenge_id FK
        bigint author_id FK
        varchar title
        text content
        varchar relevance
        varchar relevance_reason
        boolean is_private
        datetime created_at
        datetime updated_at
    }
    challenges_challengecomment {
        bigint id PK
        bigint post_id FK
        bigint author_id FK
        varchar content
        datetime created_at
    }
    challenges_challengelog {
        bigint id PK
        bigint challenge_id FK
        bigint user_id FK
        date date
        int value
        datetime created_at
        datetime updated_at
    }
    challenges_challengepostimage {
        bigint id PK
        bigint post_id FK
        varchar image
        smallint order
        datetime created_at
    }
    coach_embedding {
        bigint id PK
        varchar source_type
        int source_id
        varchar content_hash
        varchar model
        blob vector
        datetime updated_at
    }
    coach_agentrun {
        bigint id PK
        bigint user_id FK
        varchar kind
        varchar status
        json input
        json steps
        json output
        json usage
        datetime created_at
    }
```

## 4. 영역 C: 가격·통계

```mermaid
erDiagram
    prices_kind ||--o{ prices_product : "kind_id"
    prices_product ||--o{ prices_pricesummary : "product_id"
    prices_store ||--o{ prices_storeproductprice : "store_id"
    prices_product ||--o{ prices_storeproductprice : "product_id"
    prices_goodpriceshop ||--o{ prices_shopmenu : "shop_id"
    prices_kind {
        bigint id PK
        varchar code UK
        varchar name
    }
    prices_product {
        bigint id PK
        varchar source_id UK
        varchar name
        bigint kind_id FK
        varchar maker
        float volume "null"
        varchar unit
    }
    prices_pricesummary {
        bigint id PK
        bigint product_id FK
        varchar store_type
        date surveyed_on
        int min_price
        int median_price
        int max_price
        int sale_min_price "null"
        smallint store_count
    }
    prices_store {
        bigint id PK
        varchar source_id UK
        varchar name
        varchar store_type
        varchar address
        varchar sido
        varchar sigungu
        boolean is_physical
        decimal latitude "null"
        decimal longitude "null"
    }
    prices_storeproductprice {
        bigint id PK
        bigint store_id FK
        bigint product_id FK
        date surveyed_on
        int price
        boolean is_sale
        boolean is_plus_one
    }
    prices_goodpriceshop {
        bigint id PK
        varchar name
        varchar sido
        varchar sigungu
        varchar business_type
        varchar address
        date base_date
        decimal latitude "null"
        decimal longitude "null"
    }
    prices_shopmenu {
        bigint id PK
        bigint shop_id FK
        varchar name
        int price
        smallint order
    }
    stats_householdspending {
        bigint id PK
        smallint year
        smallint household_size
        varchar item_code
        varchar item_name
        int monthly_amount
        varchar source
    }
    stats_priceindex {
        bigint id PK
        varchar item_code
        varchar item_name
        date year_month
        decimal value
    }
```

## 5. 관계와 삭제 규칙

| 부모 | 자식 | FK | Null | 부모를 지우면 |
|---|---|---|---|---|
| `accounts_user` | `accounts_user_followings` | `from_user_id` | N | CASCADE (자식도 삭제) |
| `accounts_user` | `accounts_user_followings` | `to_user_id` | N | CASCADE (자식도 삭제) |
| `surveys_spendingtype` | `accounts_user` | `spending_type_id` | Y | SET_NULL (FK를 null로) |
| `surveys_surveyaxis` | `surveys_surveyquestion` | `axis_id` | N | CASCADE (자식도 삭제) |
| `accounts_user` | `surveys_surveyresult` | `user_id` | N | CASCADE (자식도 삭제) |
| `surveys_spendingtype` | `surveys_surveyresult` | `spending_type_id` | N | PROTECT (삭제 막음) |
| `accounts_user` | `ledger_expense` | `user_id` | N | CASCADE (자식도 삭제) |
| `ledger_category` | `ledger_expense` | `category_id` | N | PROTECT (삭제 막음) |
| `challenges_challenge` | `challenges_challenge_like_users` | `challenge_id` | N | CASCADE (자식도 삭제) |
| `accounts_user` | `challenges_challenge_like_users` | `user_id` | N | CASCADE (자식도 삭제) |
| `accounts_user` | `challenges_challenge` | `creator_id` | N | CASCADE (자식도 삭제) |
| `ledger_category` | `challenges_challenge` | `category_id` | Y | PROTECT (삭제 막음) |
| `challenges_challenge` | `challenges_membership` | `challenge_id` | N | CASCADE (자식도 삭제) |
| `accounts_user` | `challenges_membership` | `user_id` | N | CASCADE (자식도 삭제) |
| `challenges_challengepost` | `challenges_challengepost_like_users` | `challengepost_id` | N | CASCADE (자식도 삭제) |
| `accounts_user` | `challenges_challengepost_like_users` | `user_id` | N | CASCADE (자식도 삭제) |
| `challenges_challenge` | `challenges_challengepost` | `challenge_id` | N | CASCADE (자식도 삭제) |
| `accounts_user` | `challenges_challengepost` | `author_id` | N | CASCADE (자식도 삭제) |
| `challenges_challengepost` | `challenges_challengecomment` | `post_id` | N | CASCADE (자식도 삭제) |
| `accounts_user` | `challenges_challengecomment` | `author_id` | N | CASCADE (자식도 삭제) |
| `challenges_challenge` | `challenges_challengelog` | `challenge_id` | N | CASCADE (자식도 삭제) |
| `accounts_user` | `challenges_challengelog` | `user_id` | N | CASCADE (자식도 삭제) |
| `challenges_challengepost` | `challenges_challengepostimage` | `post_id` | N | CASCADE (자식도 삭제) |
| `prices_kind` | `prices_product` | `kind_id` | N | PROTECT (삭제 막음) |
| `prices_product` | `prices_pricesummary` | `product_id` | N | CASCADE (자식도 삭제) |
| `prices_store` | `prices_storeproductprice` | `store_id` | N | CASCADE (자식도 삭제) |
| `prices_product` | `prices_storeproductprice` | `product_id` | N | CASCADE (자식도 삭제) |
| `prices_goodpriceshop` | `prices_shopmenu` | `shop_id` | N | CASCADE (자식도 삭제) |
| `accounts_user` | `coach_agentrun` | `user_id` | N | CASCADE (자식도 삭제) |

- 회원 탈퇴는 CASCADE 전에 `User.delete()`가 방장을 다른 멤버에게 넘겨, 남은 멤버의 챌린지가 함께 지워지지 않는다.
- M:N 연결 테이블의 CASCADE는 Django ORM이 처리한다.

## 6. 복합 고유·인덱스

| 테이블 | 종류 | 컬럼 |
|---|---|---|
| `accounts_user_followings` | UNIQUE | `from_user_id`, `to_user_id` |
| `ledger_expense` | INDEX | `user_id`, `spent_on` |
| `challenges_challenge_like_users` | UNIQUE | `challenge_id`, `user_id` |
| `challenges_membership` | UNIQUE | `challenge_id`, `user_id` |
| `challenges_challengepost_like_users` | UNIQUE | `challengepost_id`, `user_id` |
| `challenges_challengelog` | UNIQUE | `challenge_id`, `user_id`, `date` |
| `prices_pricesummary` | UNIQUE | `product_id`, `store_type`, `surveyed_on` |
| `prices_store` | INDEX | `latitude`, `longitude` |
| `prices_storeproductprice` | UNIQUE | `store_id`, `product_id`, `surveyed_on` |
| `prices_storeproductprice` | INDEX | `product_id`, `surveyed_on` |
| `prices_goodpriceshop` | UNIQUE | `name`, `address` |
| `prices_goodpriceshop` | INDEX | `latitude`, `longitude` |
| `stats_householdspending` | UNIQUE | `year`, `household_size`, `item_code` |
| `stats_priceindex` | UNIQUE | `item_code`, `year_month` |
| `coach_embedding` | UNIQUE | `source_type`, `source_id` |
