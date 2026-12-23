# 모이(moi) ERD

`데이터_정의서_v3.md` 기준이다(2026-12-23 현재 코드에 맞춰 갱신). 컬럼의 길이, 기본값, 코드값은 데이터 정의서를 따른다.

- 테이블은 27개다: M:N 연결 테이블 3개, F1334로 만든 2개(`prices_store`, `prices_storeproductprice`), 12/22에 추가한 게시글 사진 `challenges_challengepostimage`를 포함한다.
- F1334 변경: `prices_goodpriceshop`에 `latitude`, `longitude`를 추가했다.
- `accounts_user`의 Django 기본 컬럼과 Django 기본 테이블(권한, 세션, 토큰)은 생략했다.
- 같은 내용의 dbdiagram.io용 코드는 `ERD_v3.dbml`에 있다.
- 표기: PK 기본키, FK 외래키, UK 고유. 같은 테이블에서 "UK1"이 붙은 컬럼은 묶어서 하나의 복합 고유 제약이다.

## 1. 전체 개요

테이블 사이의 관계만 보여 준다. 컬럼은 1.1~1.3의 영역별 ERD에 있다.

| 영역 | 테이블 |
|---|---|
| A. 회원·가계부·소비 MBTI | `accounts_*`, `ledger_*`, `surveys_*` (8개) |
| B. 챌린지·AI | `challenges_*`, `coach_*` (10개, 게시글 사진 포함) |
| C. 가격·통계 | `prices_*`, `stats_*` (9개, 신규 2개 포함) |

`accounts_user`는 A에 속한다. 각 영역 그림에서 다른 영역의 테이블은 연결에 필요한 컬럼만 적었다.

```mermaid
erDiagram
    accounts_user ||--o{ accounts_user_followings : "팔로우"
    surveys_spendingtype |o--o{ accounts_user : "최근 유형"
    accounts_user ||--o{ ledger_expense : "기록"
    ledger_category ||--o{ ledger_expense : "분류"
    surveys_surveyaxis ||--o{ surveys_surveyquestion : "문항"
    accounts_user ||--o{ surveys_surveyresult : "판정"
    surveys_spendingtype ||--o{ surveys_surveyresult : "결과"

    accounts_user ||--o{ challenges_challenge : "개설"
    ledger_category |o--o{ challenges_challenge : "분류"
    challenges_challenge ||--o{ challenges_membership : "참여"
    accounts_user ||--o{ challenges_membership : "참여"
    challenges_challenge ||--o{ challenges_challenge_like_users : "좋아요"
    challenges_challenge ||--o{ challenges_challengepost : "게시글"
    challenges_challengepost ||--o{ challenges_challengepost_like_users : "좋아요"
    challenges_challengepost ||--o{ challenges_challengepostimage : "사진"
    challenges_challengepost ||--o{ challenges_challengecomment : "댓글"
    challenges_challenge ||--o{ challenges_challengelog : "기록"
    accounts_user ||--o{ coach_agentrun : "실행"
    challenges_challengepost |o..o| coach_embedding : "다형 참조"

    prices_kind ||--o{ prices_product : "분류"
    prices_product ||--o{ prices_pricesummary : "요약"
    prices_product ||--o{ prices_storeproductprice : "판매점별 가격"
    prices_store ||--o{ prices_storeproductprice : "조사 가격"
    prices_goodpriceshop ||--o{ prices_shopmenu : "메뉴"

    stats_householdspending
    stats_priceindex
```

- 챌린지·게시글의 좋아요와 댓글·게시글·기록 테이블은 모두 `accounts_user`와도 연결되지만 개요에서는 선을 생략했다(1.2 참조).
- `coach_embedding`의 점선은 FK가 아닌 다형 참조다.
- `stats_*`는 다른 테이블과 연결되지 않는다.

### 1.1 영역 A: 회원·가계부·소비 MBTI

```mermaid
erDiagram
    accounts_user ||--o{ accounts_user_followings : "팔로우함"
    accounts_user ||--o{ accounts_user_followings : "팔로우받음"
    surveys_spendingtype |o--o{ accounts_user : "최근 유형"
    accounts_user ||--o{ ledger_expense : "기록"
    ledger_category ||--o{ ledger_expense : "분류"
    surveys_surveyaxis ||--o{ surveys_surveyquestion : "문항"
    accounts_user ||--o{ surveys_surveyresult : "판정"
    surveys_spendingtype ||--o{ surveys_surveyresult : "결과 유형"

    accounts_user {
        bigint id PK
        varchar username UK "아이디"
        varchar password "해시"
        varchar nickname UK "닉네임, null"
        varchar bio "소개"
        smallint household_size "1, 2, 3"
        bigint spending_type_id FK "SET_NULL, null"
        json fixed_cost_codes "고정비 code, null"
        varchar avatar "프로필 사진"
        datetime token_used_at "null"
        datetime date_joined "가입일"
    }

    accounts_user_followings {
        bigint id PK
        bigint from_user_id FK "UK1"
        bigint to_user_id FK "UK1"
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
        bigint user_id FK "CASCADE"
        bigint category_id FK "PROTECT"
        varchar title
        int amount "1 이상"
        date spent_on "INDEX(user, spent_on)"
        boolean is_planned "계획/충동"
        varchar memo
        datetime created_at
        datetime updated_at
    }

    surveys_spendingtype {
        bigint id PK
        varchar code UK "예: PVX"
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
        bigint axis_id FK "CASCADE"
        smallint order UK
        varchar content
        varchar agree_letter
    }

    surveys_surveyresult {
        bigint id PK
        bigint user_id FK "CASCADE"
        bigint spending_type_id FK "PROTECT"
        varchar source "quiz, ledger_ai"
        json answers "null"
        json axis_scores "null"
        text reason
        date period_start "null"
        date period_end "null"
        datetime created_at
    }
```

### 1.2 영역 B: 챌린지·AI

`accounts_user`와 `ledger_category`는 영역 A의 테이블이다.

```mermaid
erDiagram
    accounts_user ||--o{ challenges_challenge : "개설"
    ledger_category |o--o{ challenges_challenge : "분류"
    challenges_challenge ||--o{ challenges_membership : "참여"
    accounts_user ||--o{ challenges_membership : "참여"
    challenges_challenge ||--o{ challenges_challenge_like_users : "좋아요"
    accounts_user ||--o{ challenges_challenge_like_users : "좋아요"
    challenges_challenge ||--o{ challenges_challengepost : "게시글"
    accounts_user ||--o{ challenges_challengepost : "작성"
    challenges_challengepost ||--o{ challenges_challengepost_like_users : "좋아요"
    accounts_user ||--o{ challenges_challengepost_like_users : "좋아요"
    challenges_challengepost ||--o{ challenges_challengepostimage : "사진"
    challenges_challengepost ||--o{ challenges_challengecomment : "댓글"
    accounts_user ||--o{ challenges_challengecomment : "작성"
    challenges_challenge ||--o{ challenges_challengelog : "기록"
    accounts_user ||--o{ challenges_challengelog : "기록"
    accounts_user ||--o{ coach_agentrun : "실행"
    challenges_challengepost |o..o| coach_embedding : "다형 참조"

    accounts_user {
        bigint id PK "영역 A"
    }

    ledger_category {
        bigint id PK "영역 A"
    }

    challenges_challenge {
        bigint id PK
        bigint creator_id FK "CASCADE"
        bigint category_id FK "PROTECT, null"
        varchar title
        varchar what
        text description
        date start_on
        date end_on
        int target_amount "null"
        varchar target_text
        smallint target_count "null"
        varchar target_count_unit "day, week, total"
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
        bigint challenge_id FK "UK1"
        bigint user_id FK "UK1"
        datetime joined_at
        datetime left_at "null=활동 중"
    }

    challenges_challenge_like_users {
        bigint id PK
        bigint challenge_id FK "UK1"
        bigint user_id FK "UK1"
    }

    challenges_challengepost {
        bigint id PK
        bigint challenge_id FK "CASCADE"
        bigint author_id FK "CASCADE"
        varchar title
        text content
        varchar relevance "related, unrelated, unknown"
        varchar relevance_reason
        boolean is_private
        datetime created_at
        datetime updated_at
    }

    challenges_challengepost_like_users {
        bigint id PK
        bigint challengepost_id FK "UK1"
        bigint user_id FK "UK1"
    }

    challenges_challengepostimage {
        bigint id PK
        bigint post_id FK "CASCADE"
        varchar image "challenge_posts/"
        smallint order
        datetime created_at
    }

    challenges_challengecomment {
        bigint id PK
        bigint post_id FK "CASCADE"
        bigint author_id FK "CASCADE"
        varchar content
        datetime created_at
    }

    challenges_challengelog {
        bigint id PK
        bigint challenge_id FK "UK1"
        bigint user_id FK "UK1"
        date date "UK1"
        int value
        datetime created_at
        datetime updated_at
    }

    coach_embedding {
        bigint id PK
        varchar source_type "UK1, challenge_post"
        int source_id "UK1, 다형 참조"
        varchar content_hash
        varchar model
        binary vector
        datetime updated_at
    }

    coach_agentrun {
        bigint id PK
        bigint user_id FK "CASCADE"
        varchar kind
        varchar status
        json input
        json steps
        json output
        json usage
        datetime created_at
    }
```

### 1.3 영역 C: 가격·통계 (F1334 포함)

사용자 테이블과 연결되지 않는 공공 데이터 영역이다. `prices_store`, `prices_storeproductprice`는 신규, `prices_goodpriceshop`은 좌표 컬럼이 추가되는 변경 테이블이다.

```mermaid
erDiagram
    prices_kind ||--o{ prices_product : "분류"
    prices_product ||--o{ prices_pricesummary : "매장 종류별 요약"
    prices_product ||--o{ prices_storeproductprice : "판매점별 가격"
    prices_store ||--o{ prices_storeproductprice : "조사 가격"
    prices_goodpriceshop ||--o{ prices_shopmenu : "메뉴"

    prices_kind {
        bigint id PK
        varchar code UK
        varchar name
    }

    prices_product {
        bigint id PK
        varchar source_id UK "goodId"
        varchar name
        bigint kind_id FK "PROTECT"
        varchar maker
        float volume "null"
        varchar unit "g, ml, ea"
    }

    prices_pricesummary {
        bigint id PK
        bigint product_id FK "UK1"
        varchar store_type "UK1"
        date surveyed_on "UK1"
        int min_price
        int median_price
        int max_price
        int sale_min_price "null"
        smallint store_count
    }

    prices_store {
        bigint id PK "신규"
        varchar source_id UK "entpId"
        varchar name
        varchar store_type
        varchar address
        varchar sido "INDEX"
        varchar sigungu "INDEX"
        decimal latitude "null"
        decimal longitude "null"
        boolean is_physical
    }

    prices_storeproductprice {
        bigint id PK "신규"
        bigint store_id FK "UK1"
        bigint product_id FK "UK1"
        date surveyed_on "UK1"
        int price
        boolean is_sale
        boolean is_plus_one
    }

    prices_goodpriceshop {
        bigint id PK "변경"
        varchar name "UK1"
        varchar sido "INDEX"
        varchar sigungu "INDEX"
        varchar business_type "INDEX"
        varchar address "UK1"
        date base_date
        decimal latitude "추가, null"
        decimal longitude "추가, null"
    }

    prices_shopmenu {
        bigint id PK
        bigint shop_id FK "CASCADE"
        varchar name
        int price
        smallint order "1~4"
    }

    stats_householdspending {
        bigint id PK
        smallint year "UK1"
        smallint household_size "UK1"
        varchar item_code "UK1"
        varchar item_name
        int monthly_amount
        varchar source
    }

    stats_priceindex {
        bigint id PK
        varchar item_code "UK1"
        varchar item_name
        date year_month "UK1"
        decimal value
    }
```

## 2. 관계 표

| 부모 | 자식 | 관계 | 삭제 시 | 설명 |
|---|---|---|---|---|
| `accounts_user` | `accounts_user_followings` | 1 : N (×2) | CASCADE | 사용자 간 팔로우 (M:N, 비대칭) |
| `surveys_spendingtype` | `accounts_user` | 0..1 : N | SET NULL | 사용자의 최근 소비 MBTI |
| `accounts_user` | `ledger_expense` | 1 : N | CASCADE | 가계부 지출 |
| `ledger_category` | `ledger_expense` | 1 : N | PROTECT | 지출 카테고리 |
| `surveys_surveyaxis` | `surveys_surveyquestion` | 1 : N | CASCADE | 축별 문항 |
| `accounts_user` | `surveys_surveyresult` | 1 : N | CASCADE | 판정 기록 |
| `surveys_spendingtype` | `surveys_surveyresult` | 1 : N | PROTECT | 판정된 유형 |
| `accounts_user` | `challenges_challenge` | 1 : N | CASCADE | 방장. 탈퇴 시 다른 멤버에게 넘김 |
| `ledger_category` | `challenges_challenge` | 0..1 : N | PROTECT | null이면 전체 |
| `challenges_challenge` ↔ `accounts_user` | `challenges_membership` | M : N | CASCADE | 참여(중간 테이블에 참여·나간 시각) |
| `challenges_challenge` ↔ `accounts_user` | `challenges_challenge_like_users` | M : N | CASCADE | 챌린지 좋아요 |
| `challenges_challenge` | `challenges_challengepost` | 1 : N | CASCADE | 모임 게시글 |
| `accounts_user` | `challenges_challengepost` | 1 : N | CASCADE | 게시글 작성자 |
| `challenges_challengepost` ↔ `accounts_user` | `challenges_challengepost_like_users` | M : N | CASCADE | 게시글 좋아요 |
| `challenges_challengepost` | `challenges_challengepostimage` | 1 : N | CASCADE | 게시글 사진(글 하나에 최대 10장). 행을 지우면 파일도 지움 |
| `challenges_challengepost` | `challenges_challengecomment` | 1 : N | CASCADE | 댓글 |
| `accounts_user` | `challenges_challengecomment` | 1 : N | CASCADE | 댓글 작성자 |
| `challenges_challenge` | `challenges_challengelog` | 1 : N | CASCADE | 하루 기록 |
| `accounts_user` | `challenges_challengelog` | 1 : N | CASCADE | 기록한 사람. 멤버십과는 연결하지 않음 |
| `accounts_user` | `coach_agentrun` | 1 : N | CASCADE | AI Agent 실행 기록 |
| `prices_kind` | `prices_product` | 1 : N | PROTECT | 품목별 상품 |
| `prices_product` | `prices_pricesummary` | 1 : N | CASCADE | 매장 종류별 가격 요약 |
| `prices_product` | `prices_storeproductprice` | 1 : N | CASCADE | **신규** 판매점별 가격 |
| `prices_store` | `prices_storeproductprice` | 1 : N | CASCADE | **신규** 판매점의 조사 가격 |
| `prices_goodpriceshop` | `prices_shopmenu` | 1 : N | CASCADE | 업소 메뉴(최대 4개) |

## 3. FK로 연결하지 않은 참조

| 테이블 | 컬럼 | 가리키는 대상 | 이유 |
|---|---|---|---|
| `coach_embedding` | (`source_type`, `source_id`) | `challenges_challengepost.id` | 글 종류를 `source_type`으로 구분하는 다형 참조. 지금은 `challenge_post`만 사용 |
| `accounts_user` | `fixed_cost_codes` (JSON) | `ledger_category.code` 목록 | 사용자 설정값으로 저장 |
| `prices_pricesummary`, `prices_store` | `store_type` | 매장 종류 코드표 | 코드값(choices) |
| `stats_householdspending`, `stats_priceindex` | `item_code` | 외부 통계 항목 | 서비스 카테고리와의 묶음은 `stats/mapping.py` |

`prices_*`(공공 가격·업소)와 `stats_*`(통계)는 사용자 테이블과 직접 연결되지 않는다. 주변 추천에서 쓰는 사용자 좌표와 `my_price`는 어떤 테이블에도 저장하지 않는다.

## 4. 데이터 흐름

```mermaid
flowchart LR
    subgraph 외부
        P[참가격 API]
        G[착한가격업소 CSV<br/>+ 위도·경도]
        C[판매점 좌표 CSV]
        E[한국은행 ECOS]
        K[KOSIS]
        AI[SSAFY GMS]
    end
    P -->|fetch_prices| prices_kind & prices_product & prices_store & prices_storeproductprice
    prices_storeproductprice -->|집계| prices_pricesummary
    C -->|entpId 매칭| prices_store
    G -->|import_shops| prices_goodpriceshop & prices_shopmenu
    E -->|fetch_price_index| stats_priceindex
    K -->|fetch_household| stats_householdspending
    AI -->|결과만 저장| coach_agentrun & surveys_surveyresult & challenges_challengepost
```
