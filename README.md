# 모이(moi) — 소비 습관 챌린지

가계부로 나의 **소비 MBTI**를 알고, **시뮬레이션**으로 아낄 금액을 계산한 뒤, **챌린지 모임**에서 함께 실천하는 서비스입니다.

> **데이터는 설계 문서의 '추천 조합'을 전제로 만들었습니다.** 키를 `backend/.env`에 넣고 `collect_data`를 실행하면 DB가 채워집니다.
> 참가격 생필품 가격 · 착한가격업소 · 한국은행 소비자물가지수 · KOSIS 가계동향조사 ([데이터 넣기](#데이터-넣기))

**서비스 주소:** https://earlybird-moi.duckdns.org (AWS EC2, HTTPS)

## 팀원과 업무 분담

SSAFY 16기 Python 트랙 구미 2반 **EarlyBird**

| 이름 | 역할 | 맡은 일 |
|---|---|---|
| 이혜영 | 팀장·PM, 백엔드 | 규칙 시뮬레이션과 절약 방법 비교, 규칙 챌린지와 성공 캘린더, 혼자 하기·비공개 메모, AI 챌린지 추천 Agent, 착한가격업소·참가격·가계동향 데이터, 주변 절약 판매처, 예정 지출, 자동 로그아웃, 화면 디자인·로고·MBTI 캐릭터 그림 교체, 명세서 v3, AWS 배포 |
| 최준혁 | 프론트엔드 리드, 백엔드 | 프로젝트 초기 구성, Vue 화면과 사용자 경험, 회원·프로필, 가계부·고정비·카테고리, 소비 MBTI 8유형과 간이 검사, AI 소비 유형 결과 안정화, 시뮬레이션 화면 통합, 챌린지 게시판·사진·추천과 목표 종류(금액·횟수), 생필품 가격 그래프, 착한가격업소 좌표, 접근 권한 점검 |

기능마다 주로 맡은 사람을 적었고, 화면과 테스트는 함께 고쳤습니다.

## 목표와 구현 정도

**목표:** 소비를 기록하는 데서 끝나지 않고, 습관을 바꾸면 얼마를 아끼는지 금액으로 보여 준 뒤 바로 챌린지로 이어 줍니다. 대상은 대학생·취업 준비생, 사회초년생, 자취생과 1인 가구입니다.

```
가계부 기록 → 소비 분석·소비 MBTI → 시뮬레이션(절약액) → 챌린지 참여 → 성공 캘린더·게시판 → 다시 기록
```

자율 주제라 명세의 '도서'를 **챌린지**(추천·커뮤니티)와 **착한가격업소·생필품**(데이터)으로 바꿔 적용했습니다.

| 번호 | 요구사항 | 구현 | 상태 |
|---|---|---|:---:|
| F1301 | 추천 | 규칙 기반 챌린지 추천, AI 챌린지 추천, 더 싼 상품과 주변 판매처 추천 | 완료 |
| F1302 | API 활용 | 참가격, 한국은행 ECOS, KOSIS, 생성형 AI(GMS), 카카오맵 | 완료 |
| F1303 | 커뮤니티 | 챌린지 게시판(사진 10장), 댓글, 좋아요, 팔로우, 예시 fixture | 완료 |
| F1304 | RESTful 원칙 | 자원 중심 주소, HTTP 메서드와 상태 코드 구분 | 완료 |
| F1305 | 배포 (선택) | AWS EC2 한 대, Nginx, HTTPS | 완료 |
| NF1301 | Git 활용 | 브랜치·커밋 원칙과 브랜치별 용도 정리, PR로 병합 | 완료 |
| NF1302 | API Key 관리 | 키는 서버 `.env`에만 두고 저장소에서 제외 | 완료 |
| NF1303 | 데이터 500건 이상 | 실제 착한가격업소 12,934곳을 fixture로 제공 | 완료 |
| NF1304 | 페이지 5개 이상 | 화면 20개 | 완료 |

- 자동 테스트는 백엔드 208개, 화면 205개가 모두 통과했습니다 (2026-12-23).
- **한계:** 절약액은 규칙을 매일 지킨다고 가정한 추정값입니다. 가격은 조사일·기준일의 값이라 지금과 다를 수 있습니다. 참가격 판매점은 좌표가 있는 곳이 적어 현재 위치로 찾으면 결과가 적습니다.
- 요구사항 전체 목록은 [기능명세서](docs/명세서_v3/기능명세서_v3.md)에 있습니다.
- 12회차 기획·설계 문서는 [기획설계서](docs/기획설계/기획설계서.md), 발표자료는 [docs/발표자료](docs/발표자료/)에 있습니다.

## 실행 화면

| 홈 | 가계부 | 소비 분석 |
|---|---|---|
| ![홈](docs/screenshots/home.png) | ![가계부](docs/screenshots/ledger.png) | ![소비 분석](docs/screenshots/analysis.png) |

| 시뮬레이션 | AI 챌린지 추천 | 챌린지 성공 캘린더 |
|---|---|---|
| ![시뮬레이션](docs/screenshots/plan.png) | ![AI 챌린지 추천](docs/screenshots/recommend.png) | ![챌린지 성공 캘린더](docs/screenshots/challenge.png) |

| 소비 MBTI | 생필품 가격 비교 | 내 주변 싼 곳 |
|---|---|---|
| ![소비 MBTI](docs/screenshots/mbti.png) | ![생필품 가격 비교](docs/screenshots/product.png) | ![내 주변 싼 곳](docs/screenshots/nearby.png) |

배포된 버전의 화면입니다 (2026-12-23). 홈·생필품 가격 비교·내 주변 싼 곳은 [배포 사이트](https://earlybird-moi.duckdns.org)에서, 로그인이 필요한 나머지 화면은 같은 버전을 샘플 계정으로 실행해 찍었습니다.

## Git 협업 규칙 (NF1301)

13회차 과제 명세의 **1. 필수 요구사항 1) Git 활용**(6–7쪽)을 따른다. 아래 규칙은 통합 브랜치인 `develop`을 기준으로 작성한 **팀 규칙**이며, 2026-12-19에 문서로 정했다. GitHub 기본 브랜치는 2026-12-23에 최종 제출 브랜치인 `master`로 바꿨다. AI 도구에도 같은 규칙을 적용한다. [AGENTS.md](AGENTS.md)

### 브랜치 생성 원칙

- **기준 브랜치**는 `develop`이다. 작업 브랜치의 시작점과 일반 PR의 대상은 `develop`으로 둔다. `master`는 **최종 제출 브랜치**로, 발표 전날 `develop`을 `master`에 한 번 병합한다 (12/19 회의 결정). 평소 작업이나 PR 대상으로 쓰지 않는다.
- 작업을 시작하기 전에 담당자와 변경 범위를 공유하고, 겹치는 파일이나 API·스키마 변경이 있으면 먼저 조율한다. 브랜치는 **기능·주제 단위**로 만들고, 같은 주제의 후속 작업은 병합된 뒤에도 그 브랜치에서 이어 한다. 이어 쓸 때는 먼저 `git merge origin/develop`으로 최신화하며, 주제가 끝나면 브랜치를 삭제한다.
- 브랜치 이름은 `<type>/<scope>-<topic>`으로 정한다. 영문 소문자와 하이픈으로 주제를 드러내며, `update`처럼 막연한 단어는 피한다. 만들기 전에 [브랜치 표](#제출-증빙과-종료-점검)에서 같은 주제의 브랜치가 있는지 확인해 있으면 이어 쓰고, 삭제한 이름은 다른 주제에 다시 쓰지 않는다. 이슈가 있으면 PR에 연결한다.
- 작업 트리가 깨끗한 상태에서 새 주제를 시작할 때 아래 순서로 브랜치를 만든다. 기존 변경이 있으면 먼저 소속 작업을 확인하고 보존한다.

```bash
git status --short --branch
git fetch origin
git switch -c feat/simulation-goal-preview origin/develop
```

- 작업이 끝나면 GitHub에서 작업 브랜치 → `develop` PR을 만들고 팀원 리뷰를 거쳐 병합한다. PR에 변경 내용, 검증 결과, 미검증 항목을 적는다. 공용 브랜치 직접 푸시와 공유한 브랜치의 강제 푸시는 금지한다.
- 충돌이나 잘못된 기준 브랜치 등 문제가 생기면 관련 팀원과 변경 의도를 확인해 해결한다. PR이나 이슈에 **발생 상황·영향 범위·원인·해결·재발 방지**를 남긴다.

### 커밋 내역 기록 원칙

제목은 **`<type>(<scope>): <변경 내용>`**으로 작성한다. `scope`에는 `ledger`, `simulation`, `coach`, `git`처럼 작업 영역을 쓴다. 변경 내용은 팀원이 제목만 보고 이해할 수 있도록 구체적인 한 줄로 쓰며, 한국어를 사용할 수 있다. 변경 이유나 API 계약처럼 제목에 담기 어려운 내용은 본문에 적는다.

| 유형 | 용도 | 브랜치·커밋 예시 |
|---|---|---|
| `feat` | 기능 추가 | `feat/simulation-goal-preview` · `feat(simulation): 목표 달성 예상 기간 표시` |
| `fix` | 버그 수정 | `fix/ledger-date-filter` · `fix(ledger): 기간 조회 결과에 종료일 기록 포함` |
| `docs` | 문서 수정 | `docs/git-workflow` · `docs(git): 브랜치와 커밋 원칙 문서화` |
| `refactor` | 동작을 유지하는 코드 구조 개선 | `refactor/coach-tool-dispatch` · `refactor(coach): 도구 선택 로직 분리` |
| `test` | 테스트 추가·수정 | `test/challenge-member-permission` · `test(challenge): 비참여자 게시 제한 검증` |
| `chore` | 설정·의존성 관리 | `chore/frontend-lockfile` · `chore(frontend): 의존성 잠금 파일 갱신` |

- **커밋 시점**은 독립적으로 리뷰할 수 있는 변경 하나가 완료된 때다. 기능의 검증 가능한 단계, 버그 수정, 문서 변경처럼 작업 목적별로 나눈다. 같은 변경에 필요한 테스트·마이그레이션·호출부 수정은 함께 넣는다.
- 커밋 전 관련 검증을 실행하고, 작업 파일만 스테이징한 뒤 `git diff --cached --check`와 `git diff --cached`로 범위와 내용을 확인한다. 검증하지 못한 항목은 PR에 이유를 남긴다. 비밀 키, 실제 `.env`, 개인 소비 내역은 커밋에서 제외한다.
- AI가 작성한 변경도 담당 팀원이 diff와 검증 결과를 확인하고 같은 형식으로 기록한다.

### 제출 증빙과 종료 점검

2026-12-23에 `develop`의 기록으로 점검했다.

| 점검 항목 | 결과 |
|---|---|
| 커밋 제목 | 규칙을 정한 12/19 이후 커밋 205개(병합 커밋 제외)가 모두 `<type>(<scope>): <변경 내용>` 형식이다. 그 전에 만든 12/14 커밋 2개는 형식이 다르다 |
| 브랜치 이름 | PR로 병합한 브랜치가 모두 `<type>/<scope>-<topic>` 형식이다 |
| 브랜치 용도 기록 | 아래 표에 적었다. 표만 고친 `docs/branch-log-pr5-6`은 따로 적지 않았다 |
| 병합 방법 | 작업 브랜치에서 `develop`으로 PR을 만들어 병합했다. 다만 GitHub에 리뷰 승인 기록을 남긴 PR은 적다 |

**커밋 목록** ([GitLab `13-pjt`](https://lab.ssafy.com/hylee_12/13-pjt/-/commits/master), 2026-12-23)

![커밋 목록](docs/screenshots/commits.png)

브랜치별 용도는 아래와 같다. 전체 PR은 [병합된 PR 목록](https://github.com/kkotburi/moi/pulls?q=is%3Apr+is%3Amerged)에서 볼 수 있다.

| 브랜치 | 분기 기준 | 현재 확인된 용도 | PR |
|---|---|---|---|
| `develop` | 기존 브랜치 | 통합 브랜치. 작업 브랜치의 시작점이자 PR 대상 | — |
| `master` | 기존 브랜치 | 최종 제출 브랜치이자 GitHub 기본 브랜치(12/23 변경). `develop`을 PR로 병합하고 배포 서버도 이 브랜치를 쓴다 | [#58](https://github.com/kkotburi/moi/pull/58), [#61](https://github.com/kkotburi/moi/pull/61) |
| `docs/git-workflow` | `origin/develop` | Git 협업 규칙과 AGENTS.md 작업 지침 문서화, 주제 단위 브랜치 규칙 정리 | [#1](https://github.com/kkotburi/moi/pull/1), [후속 PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Adocs%2Fgit-workflow) |
| `docs/git-branch-log` | `origin/develop` | 브랜치 표 갱신 규칙 정리와 #1 기록 추가 | [#2](https://github.com/kkotburi/moi/pull/2) |
| `fix/simulation-list-requests` | `origin/develop` | 시뮬레이션 계산·저장 일치와 절약·증가 표시, 목록 페이지 이동, 요청 중복·실패 처리 | [#4](https://github.com/kkotburi/moi/pull/4) |
| `feat/challenge-rule-simulation` | `origin/develop` | 카테고리 규칙 챌린지 시뮬레이션, 일일 기록·성공 캘린더, 챌린지 추천 Agent, 혼자 하기·나가기·비공개 메모·글 좋아요, 가계부에서 불러오기 | [#5](https://github.com/kkotburi/moi/pull/5) |
| `feat/good-price-fixture` | `origin/develop` | 착한가격업소 실제 데이터 fixture(NF1303)와 참가격 API 주소 보완 | [#6](https://github.com/kkotburi/moi/pull/6) |
| `refactor/frontend-ui-fixes` | `origin/develop` | 전체 UI·UX 점검 반영: 챌린지 상세 규칙 문구 나누기·캘린더 탭 우선·오늘 기록 버튼, 끝난 챌린지 표시, 홈 리포트 기준, 분석→시뮬레이션 연결, 가계부 날짜 묶음·계획/충동 버튼 | [#9](https://github.com/kkotburi/moi/pull/9) |
| `feat/survey-mbti-characters` | `origin/develop` | 소비 MBTI 3축 8유형과 동물 캐릭터, 기존 16유형 DB 전환 마이그레이션 | [#8](https://github.com/kkotburi/moi/pull/8) |
| `feat/mbti-recommend-cards` | `origin/feat/survey-mbti-characters` | MBTI 결과 아래 추천 챌린지 카드, 8유형 4+4 배치, 반반인 축 안내 (#8 병합 뒤 develop 대상으로 바뀜) | [#10](https://github.com/kkotburi/moi/pull/10) |
| `feat/prices-history-chart` | `origin/develop` | 12/19 유저테스트 절약 정보 1: 생필품 조사일별 가격을 선그래프로 (라이브러리 없이 SVG) | [#26](https://github.com/kkotburi/moi/pull/26) |
| `feat/prices-business-groups` | `origin/develop` | 12/19 유저테스트 절약 정보 3: 착한가격 가게 업종을 묶어서 고르기 (미용업·이용업 → 이·미용 등, 원본 업종은 그대로) | [#25](https://github.com/kkotburi/moi/pull/25) |
| `refactor/frontend-meeting-1219-followup` | `origin/develop` | 12/19 회의·유저테스트 중간 점검에서 빠진 것: master 용도 기록, 보고 있는 기간 크게 표시·분석 기본 기간 이번 달, 나의 물가상승률 한 문장 풀이, 착한가격 식당 시·도 드롭다운 | [#14](https://github.com/kkotburi/moi/pull/14) |
| `refactor/frontend-meeting-1219` | `origin/develop` | 12/19 회의·유저테스트 반영 1단계: 커뮤니티 화면 제거, 푸터 고정·메뉴 마우스 오버, 개발용 정보 숨김, AI 추천 결과 유지·인기 모임 카드, 간이 검사·챌린지 만들기·상세 정리, 홈→참여 챌린지, 설정 입력 알림, 기간 선택 제한 | [#11](https://github.com/kkotburi/moi/pull/11) |
| `refactor/simulation-merge` | `origin/develop` | 12/19 회의·유저테스트 반영 2단계: 시뮬레이션을 하나로 합치고 이름을 '시뮬레이션'으로, 하루 지출 상한 100원 단위, 목표 문장·직접 입력, 고정비 칩 안내, 시뮬레이션 목표 기준 챌린지 추천, 생필품→가격 비교 안내 (#11 위에 쌓아 올림, #11 병합 뒤 develop 대상으로 바꿈) | [#12](https://github.com/kkotburi/moi/pull/12) |
| `fix/challenges-rules-validation` | `origin/refactor/simulation-merge` | 12/19 회의·유저테스트 반영 3단계: 모임 글 막기 해제와 관련도 높음·낮음 배지·필터, 고정비 규칙 막기, 챌린지 카테고리 필수·시작일 오늘부터·설명 2,000자 검증, 같은 비밀번호 막기와 현재 비밀번호 확인 (#12 위에 쌓아 올림, 앞 PR 병합 뒤 develop 대상으로 바꿈) | [#13](https://github.com/kkotburi/moi/pull/13) |
| `refactor/ledger-sample-data` | `origin/fix/challenges-rules-validation` | 12/19 회의 반영: `load_sample`에서 예시 가게·커뮤니티 글·저장한 시뮬레이션을 빼고 카테고리 없는 챌린지를 바꿈 (#13 위에 쌓아 올림, 앞 PR 병합 뒤 develop 대상으로 바꿈) | [#24](https://github.com/kkotburi/moi/pull/24) |
| `feat/surveys-15-questions` | `origin/fix/challenges-rules-validation` | 12/19 회의 MBTI 2: 간이 검사 18 → 15문항(축마다 5개라 50%가 나오지 않음), 기존 DB 전환 마이그레이션 (#13 위에 쌓아 올림, 앞 PR 병합 뒤 develop 대상으로 바꿈) | [#23](https://github.com/kkotburi/moi/pull/23) |
| `feat/challenges-solo-board` | `origin/fix/challenges-rules-validation` | 12/19 회의 만들기 12·13: 혼자 하기도 게시판(혼자 하는 동안 만든 사람만 봄), 함께하기로 바꿀 때 글 공개 알림 (#13 위에 쌓아 올림, 앞 PR 병합 뒤 develop 대상으로 바꿈) | [#21](https://github.com/kkotburi/moi/pull/21) |
| `feat/challenges-mbti-recommend` | `origin/fix/challenges-rules-validation` | 12/19 회의 백엔드 2: 챌린지 추천에 소비 MBTI 반영, 추천 제목 통일과 추천 이유 표시 (#13 위에 쌓아 올림, 앞 PR 병합 뒤 develop 대상으로 바꿈) | [#20](https://github.com/kkotburi/moi/pull/20) |
| `feat/surveys-guest-quiz` | `origin/fix/challenges-rules-validation` | 12/19 회의 유저 2: 로그인 없이 간이 검사(결과만 계산), 가입하면 결과 저장하고 홈으로 (#13 위에 쌓아 올림, 앞 PR 병합 뒤 develop 대상으로 바꿈) | [#19](https://github.com/kkotburi/moi/pull/19) |
| `feat/accounts-availability-check` | `origin/fix/challenges-rules-validation` | 12/19 회의 유저 5: 가입 전 아이디·닉네임 중복 미리 확인 API와 가입 화면 안내 (#13 위에 쌓아 올림, 앞 PR 병합 뒤 develop 대상으로 바꿈) | [#18](https://github.com/kkotburi/moi/pull/18) |
| `feat/profile-challenge-lists` | `origin/fix/challenges-rules-validation` | 12/19 회의 프로필 1·2·4: 프로필에 참여한·만든·좋아요한(내 프로필만) 챌린지와 작성한 글 탭, 목록 필터 `member`·`liked`와 작성한 글 API (#13 위에 쌓아 올림, 앞 PR 병합 뒤 develop 대상으로 바꿈) | [#17](https://github.com/kkotburi/moi/pull/17) |
| `feat/ledger-fixed-cost-categories` | `origin/fix/challenges-rules-validation` | 12/19 회의 가계부 1 결정(12/20): 고정비 카테고리를 사용자마다 고르기, 가계부 고정비 합계·배지, 줄이기 추천·시뮬레이션·규칙 챌린지·AI 추천이 내 고정비를 따름 (#13 위에 쌓아 올림, 앞 PR 병합 뒤 develop 대상으로 바꿈) | [#16](https://github.com/kkotburi/moi/pull/16) |
| `feat/accounts-profile-image` | `origin/feat/ledger-fixed-cost-categories` | 12/19 회의 프로필 6: 프로필 사진 올리기·지우기(Pillow로 256px JPEG 재저장), 아바타에 사진 표시 (마이그레이션 순서 때문에 #16 위에 쌓아 올림, 앞 PR 병합 뒤 develop 대상으로 바꿈) | [#22](https://github.com/kkotburi/moi/pull/22) |
| `feat/challenges-goal-type` | `origin/fix/challenges-rules-validation` | 12/19 회의 만들기 7 결정(12/20): 챌린지 목표를 금액·횟수 중 하나로, 횟수는 하루·일주일·기간 전체 기준 (#13 위에 쌓아 올림, 앞 PR 병합 뒤 develop 대상으로 바꿈) | [#15](https://github.com/kkotburi/moi/pull/15) |
| `fix/prices-survey-dates` | `origin/develop` | 참가격 2주 조사일 대응(가격 없는 날 건너뜀), 가계동향 통계표 DT_1L9U105로 교체, `load_sample --clear-data` | [#28](https://github.com/kkotburi/moi/pull/28) |
| `fix/frontend-audit-1220` | `origin/fix/challenges-rules-validation` | 12/20 전체 점검 반영: 직접 만든 챌린지의 성공 캘린더, 챌린지·로그인 화면 오류와 불편한 점 수정, 줄이기 안내 통일, 커뮤니티 fixture (열려 있는 #11~#26을 모두 합친 위에서 작업, 앞 PR이 모두 병합된 뒤 마지막에 병합) | [#27](https://github.com/kkotburi/moi/pull/27) |
| `fix/frontend-review-1221` | `origin/develop` | 12/21 화면 검토 반영: 예정 지출, 착한가격 메뉴, 탭·30분 자동 로그아웃과 토큰 만료, 프로필·설정 이동과 칸별 알림, 시뮬레이션·만들기·캘린더 화면 흔들림, 모바일 메뉴·참여자 위치, 대화형 AI 소비 코치 삭제 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afix%2Ffrontend-review-1221) |
| `refactor/backend-unused-apps` | `origin/develop` | 화면에서 쓰지 않는 앱(`community`, `simulations`)과 AI 실행 기록 조회 API 삭제, AI 추천의 내부 오류 문구 숨김과 식당 검색 기본 지역 전국, README를 실제 화면에 맞춤 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Arefactor%2Fbackend-unused-apps) |
| `refactor/unused-code` | `origin/develop` | 쓰지 않는 상수·함수·import·스타일 정리 (동작은 그대로) | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Arefactor%2Funused-code) |
| `feat/prices-nearby` | `origin/develop` | 주변 절약 판매처(`/nearby`): 매장별 가격·좌표 저장, 지역이나 현재 위치에서 같은 상품·메뉴를 싸게 파는 곳 비교, 카카오맵, 소비 분석 연결 카드, 위치·금액 로그 가리기, 명세서 v3 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afeat%2Fprices-nearby) |
| `refactor/frontend-nearby-layout` | `origin/develop` | 내 주변 싼 곳(주변 절약 판매처)의 넓은 화면 배치(지도 왼쪽·목록 오른쪽)와 입력 순서, 메뉴 이름, 이해하기 어려운 문구와 오해하기 쉬운 숫자 수정 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Arefactor%2Ffrontend-nearby-layout) |
| `fix/frontend-review-1222` | `origin/develop` | 12/22 전체 화면 점검 반영: AI 소비 유형 흔들림·금액 표기, 앱 대화상자, 라벨, 쪽 넘김 등 9건, 시뮬레이션 절약액에서 대체 비용 빼기와 어림값 표시, 카테고리 13종(식료품·주거·공과금·의료·병원 추가, 보험·구독) | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afix%2Ffrontend-review-1222) |
| `feat/challenges-post-images` | `origin/develop` | 챌린지 게시판 글에 사진 최대 10장 올리기·보기·수정 (1280px JPEG로 다시 저장, EXIF 제거) | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afeat%2Fchallenges-post-images) |
| `feat/simulation-multi-category` | `origin/develop` | 시뮬레이션 카테고리 전체(기본)·복수 선택: 지출을 합쳐 목표 하나로 계산, `rule-preview` API에 `categories` 추가, 챌린지 만들기는 카테고리가 하나일 때만 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afeat%2Fsimulation-multi-category) |
| `fix/simulation-calculation` | `origin/develop` | 시뮬레이션 계산 수정(서버): 하루 결제 횟수 상한을 날짜별 평균 금액과 실제로 줄어든 결제 수로 계산, 대체 비용 직접 입력·대체 없음, 기록 충분성·실제 분석 기간 응답 추가 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afix%2Fsimulation-calculation) |
| `feat/simulation-ui-compare` | `origin/develop` | 시뮬레이션 화면 개선: 날짜별 지출 막대·기록 부족 안내·가구 평균 차이, 절약 방법 비교(`rule-compare` API), 대체 비용 선택, 유지·대체·절약 막대와 지출 증가 안내 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afeat%2Fsimulation-ui-compare) |
| `feat/simulation-saving-tips` | `origin/develop` | 시뮬레이션에 실제 절약 방법 연결: 고른 지역의 목표 금액 이하 착한가격업소 메뉴, 참가격에서 단위가격이 싼 상품과 집에서 먹을 상품 (`saving-tips` API) | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afeat%2Fsimulation-saving-tips) |
| `fix/backend-access-validation` | `origin/develop` | 12/22 코드 점검에서 재현한 서버 결함 4건: 혼자 하기 챌린지 상세 비공개, 위조한 IP로 로그인 제한 우회 막기, 탈퇴 비밀번호 시도 제한, 숫자가 아닌 검색 조건 400 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afix%2Fbackend-access-validation) |
| `fix/accounts-username-ascii` | `origin/develop` | 가입 아이디에 한글을 쓰지 못하게 서버와 가입 화면에서 막기 (닉네임은 그대로) | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afix%2Faccounts-username-ascii) |
| `chore/deploy-aws-ec2` | `origin/develop` | AWS EC2 한 대 배포용 Nginx·systemd 설정과 설치·업데이트·백업·화면 업로드 스크립트, 배포 안내 문서 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Achore%2Fdeploy-aws-ec2) |
| `feat/prices-shop-coordinates` | `origin/develop` | 착한가격업소 fixture에 위도·경도 추가(상가정보 공공데이터), 외식·서비스도 현재 위치·지도로 찾기, 지역으로 찾을 때도 지도 표시, 검색 버튼을 카드 오른쪽으로 분리 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afeat%2Fprices-shop-coordinates) |
| `docs/prices-coords-source` | `origin/develop` | 매장 좌표에 쓴 상가(상권)정보를 화면 하단 데이터 출처, README, 데이터 정의서에 표기 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Adocs%2Fprices-coords-source) |
| `docs/readme-submission` | `origin/develop` | README에 제출 필수 항목(팀·업무 분담, 구현 정도, 추천 알고리즘, AI 활용, 회고)과 ERD 추가, v3 설계 문서를 현재 코드에 맞춤 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Adocs%2Freadme-submission) |
| `fix/accounts-password-token` | `origin/develop` | 비밀번호를 바꾸면 예전 로그인 토큰을 지워 다른 기기를 로그아웃시키고 바꾼 기기는 새 토큰으로 이어 쓰기, 비밀번호 변경 시도 횟수 제한 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afix%2Faccounts-password-token) |
| `refactor/frontend-design-polish` | `origin/develop` | 화면 디자인 교체: 대표색 PANTONE 14-4812 Aqua Splash(#85ced1), 사진 첫 화면과 새 홈 구성, 큰 제목·검은 윗줄 구역, 가운데 메뉴, 지출 기록 바로가기, 막대·배지 색 정리, 후속으로 간격 4px 단위·글자 크기 단계 통일과 그라데이션·별 아이콘 정리, 홈 사진 제거 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Arefactor%2Ffrontend-design-polish) |
| `style/frontend-ui-feedback` | `origin/develop` | 화면 의견 반영: 입력 검사 알림 빨간 테두리, 기록 입력 칸을 달성 현황 카드로 이동, 게시판 거르기를 글 목록 위로, 노란 하트, 기본 프로필 실루엣, 생필품 시세 카드 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Astyle%2Ffrontend-ui-feedback) |
| `refactor/frontend-mbti-characters` | `origin/develop` | 소비 MBTI 캐릭터 8종을 은은한 입체감의 같은 그림체로 다시 그리기 (유형·코드는 그대로), 후속으로 8유형 이름·요약과 금화 그림 교체 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Arefactor%2Ffrontend-mbti-characters) |
| `fix/frontend-load-errors` | `origin/develop` | 챌린지·게시글·프로필·상품 화면에서 불러오기 실패 이유(없음, 서버 오류, 연결 끊김, 로그인 끝남)를 구분해 알리고 다시 시도 버튼 추가 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afix%2Ffrontend-load-errors) |
| `fix/challenges-calendar-text` | `origin/develop` | 성공 캘린더 안내 문구의 조사 수정("그 주이" → "그 주가") | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afix%2Fchallenges-calendar-text) |
| `refactor/ledger-entry-form` | `origin/develop` | 가계부 입력 순서(날짜·카테고리·내용·금액)와 금액 쉼표, 목록에서 그 자리 수정, 무한 스크롤, 충동 표시 노란색, 교육 카테고리 추가(14종, 기본 고정비) | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Arefactor%2Fledger-entry-form) |
| `fix/frontend-mbti-guest` | `origin/develop` | 로그인하지 않고 소비 MBTI를 누르면 로그인 화면 대신 간이 검사로 이동, 저장한 결과를 볼 로그인 링크 추가 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Afix%2Ffrontend-mbti-guest) |
| `docs/deploy-master-branch` | `origin/develop` | 배포 안내의 서버 설치 브랜치를 `develop`에서 `master`로 수정 (12/23 서버를 `master`로 전환) | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Adocs%2Fdeploy-master-branch) |
| `docs/submission-artifacts` | `origin/develop` | 제출 산출물 정리: README 실행 화면·GitLab 커밋 화면·업무 분담 보완, 전체 ERD 그림, 12회차 기획·설계 문서와 발표자료 추가 | [PR](https://github.com/kkotburi/moi/pulls?q=is%3Apr+head%3Adocs%2Fsubmission-artifacts) |

## 구성

```
moi/
├── backend/    Django 5.2 + DRF (API 서버, :8000)
├── frontend/   Vue 3 + Vite + Pinia + Vue Router + Bootstrap (:5173)
└── ai-proxy/   FastAPI (AI 호출 전용, :8001, 서버 안에서만 접근)
```

```
[브라우저 Vue] ──/api/v1──▶ [Django] ──127.0.0.1──▶ [ai-proxy] ──▶ [생성형 AI]
```

- AI 키는 `ai-proxy/.env`에만 둡니다. Django와 브라우저에는 키가 없습니다.
- AI 서버가 꺼져 있어도 서비스는 동작합니다. (모임 글은 막지 않고 '확인하지 못함'으로 저장, AI 챌린지 추천은 규칙 기반 결과로 대신, MBTI AI 분석은 503 안내)

## 실행

**1. 백엔드**

```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python -X utf8 manage.py collect_data
python manage.py createsuperuser
python manage.py runserver
```

`collect_data`는 기본 데이터(카테고리·소비 MBTI)를 넣고, 키가 있는 외부 데이터만 받습니다. 자세한 내용은 [데이터 넣기](#데이터-넣기)에 있습니다.

**2. AI 프록시** (AI 기능을 쓸 때만, `.env`에 `AI_API_KEY` 입력)

```powershell
cd ai-proxy
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn main:app --host 127.0.0.1 --port 8001
```

**3. 프론트엔드**

```powershell
cd frontend
npm install
npm run dev
```

http://localhost:5173 접속. `/api` 요청은 Vite proxy가 Django(8000)로 넘깁니다.

**테스트:** 백엔드 `cd backend` 후 `python manage.py test` (AI 호출은 mock 처리) · 화면 `cd frontend` 후 `npm test`

## 기능과 앱

| 번호 | 기능 | 백엔드 앱 | 화면 |
|:---:|---|---|---|
| 1 | 회원가입, 로그인, 로그아웃, 회원탈퇴, 프로필 수정, 비밀번호 변경 | `accounts` | `/signup` `/login` `/settings` |
| 2 | **커뮤니티(챌린지 게시판)**: 게시글 작성·상세·목록·수정·삭제, 사진 최대 10장 | `challenges` | `/challenges/:id` `/challenges/:id/posts/:postId` |
| 3 | 댓글, 좋아요, 팔로우 | `challenges`, `accounts` | `/challenges/:id/posts/:postId` `/profiles/:username` |
| 4 | 가계부 입력, **기간(시작일~종료일) 지정** 조회·요약 | `ledger` | `/ledger` |
| 5 | 가계부 데이터 기반 **AI 소비 MBTI** 판단 | `surveys` | `/mbti` |
| 6 | **간이 검사**로 MBTI 판단 (로그인 없이도 해 보고, 가입하면 결과 저장) | `surveys` | `/mbti/quiz` |
| 7 | **시뮬레이션**: 카테고리 하나에 규칙 하나를 정하면, 지난 기간 가계부(또는 간편 입력)로 얼마를 아낄 수 있는지 금액으로 계산 | `challenges` | `/challenges/plan` |
| 8 | **챌린지**: 개인 생성(제목·카테고리·무엇을·얼마동안·얼마나·모임 설정), 모임 참여, 멤버만 글쓰기, 댓글은 누구나, **AI 관련성 판단**, 기본 추천 | `challenges` | `/challenges` |
| 데이터 | **생필품 가격 비교**: 매장 종류별 가격, 조사일별 가격 선그래프, 더 싼 비슷한 상품 | `prices` | `/products` |
| 데이터 | **착한가격**: 정부 지정 착한가격업소(식당·이미용 등 전체 업종)를 시도·시군구·업종·대표 메뉴 가격으로 거르기 | `prices` | `/shops` |
| 데이터 | **주변 절약 판매처**: 고른 시·군·구나 현재 위치 근처에서 같은 상품·메뉴를 싸게 파는 곳을 최저가·가까운 순·균형 추천으로, 내가 낸 금액보다 얼마 싼지, 지도(카카오맵 키가 있을 때) | `prices` | `/nearby` |
| 데이터 | **또래 소비 비교**(같은 가구원 수 평균), **나의 물가상승률** | `stats` | `/analysis` |
| AI | **AI 챌린지 추천**: 가계부 소비 패턴을 분석해 지킬 만한 챌린지 규칙을 1~3개 추천 (RAG + Agent) | `coach` | `/challenges/recommend` |

### 기능별 메모

- **소비 MBTI 간이 검사**: 축(`SurveyAxis`, 예: 계획 P ↔ 즉흥 I)마다 문항이 있고, 1~4로 답하면 축별로 점수가 높은 글자를 이어 붙여 유형 코드를 만듭니다. 축 개수·글자·문항 수는 데이터로 정하므로 코드를 고치지 않아도 됩니다. (`surveys/services.py`의 `score_answers`)
  - 지금은 **3축(계획 P↔즉흥 I, 가성비 V↔가심비 E, 경험 X↔소유 O) × 5문항 = 15문항, 8유형**입니다. (12/18에 혼자↔함께 축을 빼서 16유형 → 8유형, 12/19 회의에서 18문항 → 15문항. 기존 DB는 `migrate`가 `surveys/0002`·`0003`으로 바꿔 줍니다.)
  - 유형마다 캐릭터 그림이 `frontend/public/characters/코드.webp`에 있습니다. 유형 설명(`description`)은 `강점: … / …`, `주의할 점: …`, `추천 챌린지: …` 세 줄 형식이어야 결과 화면에 칸으로 나뉘어 보입니다.
  - 축마다 문항이 **5개(홀수)** 라 양쪽 점수가 같은 50%가 나오지 않습니다. 왼쪽·오른쪽 글자 문항은 축마다 2:3 또는 3:2로 엇갈려 두어 '다 그렇다'로 답하는 버릇이 한쪽으로 크게 쏠리지 않게 했고, 문항은 축을 돌아가며 섞어 배치했습니다.
  - 문항을 고치면 `python manage.py test surveys`가 축마다 5문항·2:3 배분인지, 동점이 없는지, 모든 유형이 나올 수 있는지 확인합니다.
- **AI 소비 MBTI**: 기간 요약(카테고리별 금액·비율, 계획·충동 금액)만 AI에 보냅니다. 메모·아이디는 보내지 않습니다. AI가 등록된 유형 코드 중 하나를 골라야 저장됩니다.
- **로그인 유지**: 로그인은 브라우저 탭마다 따로입니다(`sessionStorage`). 탭을 닫거나 30분 동안 쓰지 않으면 로그아웃되고, 새 탭에서는 다시 로그인합니다 (`frontend/src/utils/session.js`). 서버도 마지막으로 쓴 때부터 35분이 지난 토큰을 지우고 401을 돌려줍니다 (`accounts/tokens.py`, `TOKEN_IDLE_SECONDS`. 화면이 사용 중임을 알리는 간격만큼 5분 여유). 토큰은 사용자마다 하나라 한 곳에서 직접 로그아웃하면 다른 탭·기기도 로그아웃됩니다.
- **예정 지출**: 가계부에 미래 날짜도 적을 수 있습니다. 목록에는 '예정'으로 보이고, 그 날짜가 되기 전에는 가계부·분석·시뮬레이션·추천·MBTI 분석의 합계에 넣지 않습니다 (`Expense.objects.counted`). 요약의 `days`도 오늘까지만 셉니다.
- **고정비**: 가계부에서 각자 고정비로 볼 카테고리를 고릅니다 (기본 주거·공과금·통신·보험·구독·교육, `accounts/user/`의 `fixed_cost_codes`). 의료·병원은 줄이지 않는 지출이라 고정비 설정과 상관없이 늘 빠집니다. 고정비는 매달 정해진 돈이 나가 결제 습관으로는 줄지 않으므로, 홈·분석의 줄여 볼 카테고리, 시뮬레이션, 규칙 챌린지(만드는 사람 기준), AI 추천의 줄일 카테고리 후보에서 빠집니다 (`ledger/patterns.py`의 `fixed_cost_codes`).
- **시뮬레이션**: 카테고리에 규칙 하나(결제 1건 가격 상한·하루 결제 횟수 상한·하루 지출 상한)를 정하면, 서버가 지난 기간 가계부 기록에 그 규칙을 적용해 예상 지출과 절약액을 계산하고 한 달·1년으로 환산합니다 (`challenges/rules.py`). 지금보다 줄어드는 값만 고를 수 있게 규칙별 범위를 함께 돌려주고, 고정비(가계부에서 내가 고른 카테고리, 기본 주거·공과금·통신·보험·구독·교육)는 계산하지 않습니다. 기록이 없으면 간편 입력(하루 결제 횟수·1건 가격)으로 계산합니다. 정한 목표로 바로 규칙 챌린지를 만들거나 목표가 비슷한 모집 중 챌린지에 참여할 수 있습니다.
  - 처음에는 '전체'(고정비와 의료·병원은 빠짐)이고, 카테고리를 누르면 전체가 풀리면서 누른 것들만 고릅니다. 여러 개면 지출을 모두 합쳐 목표 하나로 계산하고, 대체 비용은 결제 수 비율로 평균 냅니다. 이때 결제 1건 가격 상한과 간편 입력은 쓸 수 없고, 챌린지는 카테고리가 하나일 때만 만듭니다. API는 `category` 대신 `categories`를 보냅니다.
  - 하루 결제 횟수 상한은 전체 평균이 아니라 날짜마다 그날의 평균 금액과 실제로 줄어든 결제 수로 계산합니다. 하루 지출 상한은 몇 번을 줄였는지 알 수 없어, 줄어든 금액 ÷ 결제 1건 평균으로 어림합니다 (`substitute.count_basis`).
  - 줄인 결제의 대체 비용은 기본값(외식·배달 4,000원, 카페·간식 500원, 서비스가 정한 어림값)을 쓰고, API의 `substitute_options`로 직접 입력(`custom`, 카테고리가 하나일 때만)이나 대체 없음(`none`)을 고를 수 있습니다. 기본값은 결제 1건 평균(횟수 상한은 줄인 날의 평균)을 넘지 않게 하고, 직접 입력한 값은 낮추지 않아 절약액이 음수(지출 증가)일 수 있습니다. 지출이 늘어나는 목표로는 화면에서 챌린지를 만들 수 없습니다.
  - 응답의 `data_quality`는 결제 건수로 기록이 충분한지 알려 줍니다 (0건 `none`, 1~4건 `low`, 5~14건 `fair`, 15건 이상 `good`). 통계 기준이 아니라 서비스가 정한 값이고, AI 추천의 최소 10건 기준과는 따로 씁니다. 기간에 미래가 섞이면 오늘까지만 계산합니다 (`effective_days`).
  - 화면은 소비 진단(날짜별 막대, 45일이 넘으면 일주일씩) → 절약 방법 비교 → 목표 정하기 → 결과(그대로 쓰는 돈·대신 쓰는 돈·아끼는 돈) 순서입니다. 비교는 `challenges/rule-compare/`가 같은 계산 함수로 방법을 최대 4개 계산합니다: 금액 규칙은 평소(중앙값)보다 30% 낮은 값, 횟수 규칙은 하루 1회와 가장 많은 날보다 1회 적은 값이며, 절약되지 않는 방법은 뺍니다. AI가 아니라 규칙으로 만든 예시입니다.
  - 카테고리를 하나 고르면 결과 아래에 실제 절약 방법을 보여 줍니다(`saving-tips/`, `prices/tips.py`). 외식·카페는 고른 지역에서 대표 메뉴가 목표 금액 이하인 착한가격업소, 식료품·생필품은 참가격 최근 조사일에 자주 사는 품목마다 단위가격이 가장 싼 상품, 카페·배달은 집에서 먹을 때 살 만한 상품입니다. 목표가 1건 금액이 아니면 평소 결제 1건 평균을 기준으로 찾습니다. 가계부에 상품 이름이 없어 품목은 정해 두었고(5개 매장 이상에서 조사한 가격만), 상품 가격은 한 끼 비용이 아니므로 절약액 계산에 넣지 않습니다. 나머지 카테고리는 보여 줄 데이터가 없어 칸을 숨깁니다.
  - 12/19 회의에서 예전 '금액 시뮬레이션'(카테고리마다 목표 금액)과 하나로 합쳤습니다. 예전 주소 `/simulation`은 이 화면으로 넘어갑니다. 화면에서 쓰지 않던 예전 앱 `simulations`와 `community`는 12/21에 지웠고, 기존 DB의 테이블은 `migrate`가 정리합니다 (`ledger/0002`).
- **성공 캘린더**: 규칙이나 목표(금액·횟수)가 있는 챌린지는 매일 값을 적고 성공을 봅니다 (`challenges/logs.py`). 규칙 챌린지는 그날 값으로, 직접 만든 챌린지는 정한 기준(하루·일주일·기간 전체) 안에서 그날까지 더한 값이 목표 이하이면 성공입니다. 일주일은 시작일부터 7일씩 세고, 목표 금액은 기간 전체로 셉니다. 값은 가계부에서 불러올 수 있습니다. 기록이 생기면 카테고리·시작일·목표는 못 바꿉니다.
- **혼자 하기**: 모집하지 않는 1인 챌린지입니다. 게시판은 모임과 같이 쓰되, 혼자 하는 동안에는 글을 만든 사람만 봅니다. 함께하기로 바꾸면 그동안 쓴 글이 공개되므로 수정 화면에서 미리 알려 줍니다. (예전에 '내 메모'로 쓴 비공개 글은 그대로 나만 봅니다.)
- **챌린지 AI 판단**: 모임 글을 쓰거나 내용을 고치면 AI가 챌린지와 관련 있는지 판단해 `관련도 높음`·`관련도 낮음` 배지와 이유를 붙입니다. 글은 막지 않고 표시만 하며(12/19 회의), 게시판 필터로 거를 수 있습니다. AI 서버를 쓸 수 없을 때는 `확인하지 못함`으로 올립니다. 관련도 낮은 글을 400으로 막으려면 `backend/.env`에서 `CHALLENGE_POST_BLOCK_UNRELATED=True`.
- **챌린지 추천**: 최근 30일에 많이 쓴 카테고리와 내 소비 MBTI 유형에 맞는 카테고리(`MBTI_CATEGORY_CODES`, 유형 설명의 '추천 챌린지'를 따름)의 모집 중 챌린지를 하나씩 번갈아 고르고, 둘이 겹치는 카테고리를 먼저 고릅니다 → 부족하면 인기 챌린지. 항목마다 이유(`reason`)를 붙여 홈·소비 MBTI·챌린지 목록의 카드 아래에 보여 줍니다. (`challenges/services.py`의 `recommend`)

## 추천 알고리즘

추천은 네 가지이고, 순위와 금액은 모두 서버가 계산합니다.

| 추천 | 쓰는 데이터 | 방법 | 코드 |
|---|---|---|---|
| 챌린지 (기본) | 최근 30일 가계부, 소비 MBTI, 참여 인원·좋아요 | 아래 순서 | `challenges/services.py` |
| 챌린지 (AI) | 가계부 소비 패턴, 게시판 글, 공공 가격 | 서버가 만든 규칙 후보에서 AI가 1~3개 고르기 | `coach/recommend.py` |
| 더 싼 상품 | 참가격 | 같은 품목·단위에서 단위가격이 더 낮은 상품 | `prices/services.py` |
| 주변 판매처 | 참가격 매장, 착한가격업소, 거리 | 가격과 거리를 합친 점수 | `prices/nearby.py` |

**챌린지 기본 추천**

1. 최근 30일에 많이 쓴 카테고리 3개와, 소비 MBTI 유형에 맞는 카테고리를 구합니다.
2. 두 쪽이 겹치는 카테고리를 맨 앞에 두고, 나머지는 가계부와 MBTI를 번갈아 놓습니다.
3. 카테고리마다 지금 참여할 수 있는 챌린지를 참여 인원, 좋아요 순으로 하나씩 돌아가며 고릅니다. 이미 참여 중인 챌린지는 뺍니다.
4. 모자라면 인기 챌린지로 채우고, 카드마다 추천 이유를 붙입니다.

한 카테고리로 쏠리지 않게 번갈아 고르며, 가계부 기록이나 MBTI가 없는 사용자도 인기 챌린지를 볼 수 있습니다.

**주변 판매처의 균형 점수**

```
가격 점수 = max(0, 1 - (가격 / 후보 최저가 - 1) / 0.5)    # 최저가보다 50% 이상 비싸면 0
거리 점수 = 1 - 거리 / 반경
균형 점수 = 가격 점수 × 0.6 + 거리 점수 × 0.4
```

AI 추천의 동작은 바로 아래 절에 있습니다.

## 생성형 AI를 활용한 부분

**서비스 안에서** (SSAFY GMS, 기본 모델 `gpt-5.4-nano`, 임베딩 `text-embedding-3-small`)

| 기능 | AI가 하는 일 | 서버가 막아 주는 것 | 프롬프트 위치 |
|---|---|---|---|
| 가계부 소비 MBTI | 유형을 고르고 이유 쓰기 | 뚜렷한 축은 서버가 먼저 정하고, 등록된 8유형이 아니면 버림 | `ai-proxy/main.py`의 `/mbti` |
| 게시글 관련도 | 글이 챌린지와 관련 있는지 판단 | 글을 막지 않고 배지로만 표시 | `ai-proxy/main.py`의 `/relevance` |
| 챌린지 추천 Agent | 후보에서 1~3개 고르고 이유와 팁 쓰기, 필요한 도구 고르기 | 후보에 없는 규칙과 금액은 버리고, 실패하면 규칙 기반 결과로 대신함 | `backend/coach/recommend.py`의 `SYSTEM_PROMPT` |
| 의미 검색 (RAG) | 게시판 글을 벡터로 바꾸기 | 비공개 글과 혼자 하기 글은 검색하지 않음 | 프롬프트 없음 (`backend/coach/rag.py`) |

- 가계부는 집계값만 보내고 메모와 아이디는 보내지 않습니다. 게시글 기능은 글의 제목과 본문을 보내지만 사진은 보내지 않습니다. 사용자마다 하루 호출 횟수도 제한합니다.
- **관통 프로젝트 모듈 적용:** PJT07에서 배운 AI Proxy를 `ai-proxy/`(FastAPI)로 만들어 키를 분리했습니다.

**프롬프트를 고친 기록**

| 문제 | 처음 | 고친 뒤 |
|---|---|---|
| 소비 MBTI 설명이 딱딱하고 영어 필드 이름이 나올 수 있었음 | "요약에 있는 숫자만 쓰고, 금액은 숫자와 쉼표로만 쓴다" | "~해요" 말투, `894,200원` 같은 금액 예시, `planned_amount` 대신 "계획 소비"처럼 한국어로 쓰라는 지시를 추가 |
| 거의 같은 가계부인데 유형이 `IVX`에서 `IEX`로 바뀜 | 가계부 요약과 유형 목록만 주고 AI가 모두 고름 | 축마다 볼 지표를 정해 주고, 뚜렷한 축은 서버가 정한 글자를 그대로 쓰게 함 |

**AI 답을 코드로 바로잡은 부분**

- AI가 `137.96만원`이나 `0.8232`처럼 읽기 어렵게 쓴 값은 서버가 `1,379,600원`, `82%`로 바꿔 보여 줍니다.
- 추천 문장에 도구 결과에 없는 금액이 있으면 그 문장을 쓰지 않습니다.
- 관련도 판단의 답이 정해진 형식이 아니면 오류를 내지 않고 `확인하지 못함`으로 저장합니다.

**개발 과정에서:** 코드 작성, 점검, 테스트, 문서 정리에 Claude Code를 썼습니다. 함께 만든 커밋에는 `Co-Authored-By`를 남겼고, AI 도구가 따를 규칙은 [AGENTS.md](AGENTS.md)에 정했습니다.

## AI 챌린지 추천 (RAG + Agent)

서버가 가계부로 **소비 패턴과 챌린지 규칙 후보(예상 절약액 포함)를 먼저 계산**하고, AI는 후보 중 1~3개를 골라 이유와 실천 팁을 씁니다. 필요하면 AI가 **보조 도구를 스스로 골라(Agent)** 부르고, Django가 DB에서 찾아 준 값만 **근거로(RAG)** 씁니다. (`coach/recommend.py`)

```
추천 받기 ─▶ Django: 패턴·규칙 후보 계산 ─▶ ai-proxy /chat ─▶ AI: "참여할 수 있는 모임도 찾아 줘"
                         ▲                                      │ (tool_calls)
                         └──── 도구 실행 결과를 붙여 다시 보냄 ◀────┘   … 최대 3단계 반복 후 추천
```

| 보조 도구 | 찾는 데이터 | 코드 |
|---|---|---|
| `find_joinable_challenges` | 같은 카테고리에서 지금 참여할 수 있는 챌린지 | `coach/tools.py` |
| `search_community_tips` | **RAG 의미 검색**: 챌린지 게시판 글 중 뜻이 가까운 글 (비공개 메모·혼자 하기 글 제외) | `coach/rag.py` |
| `find_cheap_restaurants` | 착한가격업소: 지역·가격·메뉴로 찾기 | `GoodPriceShop` |
| `search_products` | 참가격: 매장 종류별 가격, 더 싼 비슷한 상품 | `prices.services` |

- **의미 검색(RAG):** 글을 `text-embedding-3-small` 벡터로 바꿔 `coach.Embedding`에 저장하고 코사인 유사도로 고릅니다. 벡터 DB 없이 파이썬으로 계산합니다(글 수천 개까지 충분). 글이 바뀌거나 지워지면 다음 검색 때 자동으로 다시 만듭니다. 미리 만들려면 `python -X utf8 manage.py build_embeddings`. '관련 없음'으로 막힌 모임 글은 검색하지 않습니다.
- **안전장치:** 도구는 로그인한 본인 데이터만 읽고(AI가 사용자를 고를 수 없음), 데이터를 바꾸는 도구는 없습니다. 금액은 서버 계산값으로 보여 주고, AI가 후보에 없는 규칙이나 금액을 쓰면 버립니다. AI를 쓸 수 없으면 규칙 기반 순위로 대신 추천합니다. 게시판 글 안의 지시는 따르지 않게 했습니다.
- **비용 제한:** 사용자당 하루 30번(`COACH_THROTTLE_RATE`), 한 번에 도구 단계 3번까지 (도구 결과는 2,500자, 규칙 후보는 5,000자까지만 AI에 보냄).
- 대화형 'AI 소비 코치'(`/coach`)는 12/21에 없앴습니다. 앱 이름과 설정 이름(`coach`, `COACH_*`)은 그대로 둡니다.

## 데이터베이스 모델링 (ERD)

테이블은 27개이고, 아래는 테이블 사이의 관계입니다. 좋아요·댓글·게시글·기록은 모두 회원(`accounts_user`)과도 연결되지만 선을 생략했습니다.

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

- 가격(`prices_*`)과 통계(`stats_*`)는 공공 데이터라 회원 테이블과 연결하지 않습니다. 점선은 외래키가 아닌 참조입니다.
- 전체 테이블을 한 장에 담은 그림은 [ERD.png](docs/ERD/ERD.png)에 있습니다.
- 컬럼까지 나온 영역별 ERD는 [ERD_v3.md](docs/명세서_v3/ERD_v3.md), dbdiagram.io용 코드는 [ERD_v3.dbml](docs/명세서_v3/ERD_v3.dbml), 컬럼 설명과 코드값은 [데이터 정의서](docs/명세서_v3/데이터_정의서_v3.md)에 있습니다.

## API (모두 `/api/v1/`로 시작, `Authorization: Token <키>`)

| 기능 | 방식 | 주소 |
|---|---|---|
| 회원가입 / 로그인 / 로그아웃 | POST | `accounts/signup/` `accounts/login/` `accounts/logout/` |
| 내 정보·프로필 수정 (고정비 카테고리 `fixed_cost_codes` 포함) | GET, PATCH | `accounts/user/` |
| 비밀번호 변경 (분당 5회. 다른 기기는 로그아웃되고, 응답의 새 토큰 `key`로 이어서 씀) | POST | `accounts/password/change/` |
| 가입 전 아이디·닉네임 중복 확인 (로그인 없이, 보낸 것만 `available`·`message`로 답함) | GET | `accounts/availability/?username=&nickname=` |
| 탈퇴 전 비밀번호 확인 (본문 `password`, 맞으면 204·틀리면 400, 분당 5회) | POST | `accounts/password/check/` |
| 회원탈퇴 (본문 `password`) | DELETE | `accounts/withdraw/` |
| 프로필 / 팔로우 / 팔로워·팔로잉 | GET / POST, DELETE / GET | `profiles/{username}/` `…/follow/` `…/followers/` `…/followings/` |
| 내 프로필 사진 올리기 (multipart `avatar`, JPG·PNG·WEBP 5MB) / 지우기 | PUT / DELETE | `accounts/avatar/` |
| 카테고리 | GET | `categories/` |
| 가계부 | GET, POST / GET, PATCH, DELETE | `expenses/?start=&end=&category=&page=&page_size=` `expenses/{id}/` |
| 기간 요약 | GET | `analysis/summary/?start=&end=` |
| MBTI 문항·축 / 유형 | GET | `surveys/questions/` `surveys/types/` `surveys/types/{code}/` |
| 간이 검사 제출·내 기록 | POST, GET | `surveys/results/` |
| 간이 검사 결과만 계산 (로그인 없이, 저장 안 함. 가입한 뒤 같은 답을 `results/`로 보내 저장) | POST | `surveys/preview/` |
| 가계부 AI 분석 (본문 `start`, `end`) | POST | `surveys/ledger-analysis/` |
| 시뮬레이션: 규칙 하나로 절약액 계산·규칙별 선택 범위 (본문 `category`, `start`, `end`, `rule_type`, `rule_value`, 간편 입력이면 `quick`, 대체 비용을 바꾸면 `substitute_options`) | POST | `challenges/rule-preview/` |
| 시뮬레이션: 절약 방법 비교 (본문은 `rule-preview`에서 `rule_type`, `rule_value`를 뺀 것) | POST | `challenges/rule-compare/` |
| 챌린지 | GET, POST / GET, PATCH, DELETE | `challenges/?category=&q=&recruiting=true&joined=true&member=아이디&liked=true&ordering=popular` `challenges/{id}/` |
| 모임 멤버 목록·참여·나가기 | GET, POST, DELETE | `challenges/{id}/members/` |
| 챌린지 좋아요 | POST, DELETE | `challenges/{id}/likes/` |
| 모임 글 | GET, POST / GET, PATCH, DELETE | `challenges/{id}/posts/?relevance=` `challenges/{id}/posts/{pid}/` |
| 모임 글 사진 (글 하나에 10장, multipart `images` 여러 개 · 수정할 때 지울 사진 `remove_images`=사진 id. JPG·PNG·WEBP 5MB, 긴 쪽 1280px JPEG로 다시 저장하며 촬영 위치 등 EXIF 제거) | POST / PATCH | `challenges/{id}/posts/` `challenges/{id}/posts/{pid}/` |
| 한 사람이 쓴 모임 글 (프로필 '작성한 글'. 공개 글만, 본인이면 비공개 메모·혼자 하기 글도) | GET | `challenge-posts/?author=아이디` |
| 모임 글 좋아요 | POST, DELETE | `challenges/{id}/posts/{pid}/likes/` |
| 모임 글 댓글 | GET, POST / DELETE | `challenges/{id}/posts/{pid}/comments/` `…/comments/{cid}/` |
| 추천 챌린지 | GET | `recommendations/challenges/?limit=3` |
| AI 챌린지 추천 (본문 `start`, `end`). 실행 기록은 관리자 화면에서 봄 | POST | `coach/challenge-recommendations/` |
| 품목 / 상품 목록 | GET | `kinds/` `products/?search=&kind=` |
| 상품 상세 (매장 종류별 가격, 가격 변화, 더 싼 상품) | GET | `products/{id}/` |
| 착한가격업소 / 상세 / 선택지 | GET | `shops/?sido=경상북도,대구광역시&sigungu=&business_type=&restaurant=true&max_price=8000&q=` `shops/{id}/` `shops/filters/?sido=` |
| 주변 절약 판매처: 생필품 / 착한가격업소 / 고를 수 있는 메뉴 | GET | `nearby/product-offers/?product=&sido=&sigungu=&my_price=` `nearby/good-price-shops/?business_type=&q=&sido=&sigungu=&my_price=` `nearby/menu-options/?business_type=&sido=&sigungu=` (지역 대신 `lat=&lng=&radius_km=&mode=balanced`) |
| 시뮬레이션의 실제 절약 방법 (지역은 선택, 없으면 가게는 빈 목록) | GET | `saving-tips/?category=cafe&my_price=3100&sido=&sigungu=` |
| 또래 소비 비교 / 나의 물가상승률 | GET | `analysis/benchmark/?start=&end=` `analysis/inflation/?start=&end=` |

- 로그인은 같은 IP·아이디로 분당 5회, 같은 IP로 시간당 60회까지 (`LOGIN_*_THROTTLE_RATE`). 모임 글 쓰기·수정은 AI를 부르므로 하루 50회까지 (`AI_RELEVANCE_THROTTLE_RATE`). 가입 전 중복 확인은 같은 IP로 시간당 60회까지 (`AVAILABILITY_THROTTLE_RATE`). 주변 절약 판매처는 같은 IP로 분당 60회까지 (`NEARBY_THROTTLE_RATE`).
- 메일 설정이 없어 비밀번호 찾기·이메일 인증 주소는 열지 않았습니다.
- 방장이 탈퇴하면 챌린지는 남고 가장 먼저 들어온 멤버가 방장이 됩니다.

ai-proxy: `POST /mbti`, `POST /relevance`, `POST /chat`, `POST /embed`, `GET /health`

## 샘플 데이터 (화면 확인용)

API 키 없이도 모든 화면을 채워 볼 수 있습니다.

```bash
cd backend
python manage.py load_sample          # 넣기 (다시 실행하면 지우고 새로 만듦)
python manage.py load_sample --clear  # 샘플만 지우기 (직접 가입한 계정·실제 데이터는 그대로)
python manage.py load_sample --clear-data  # 가격·가게·통계 샘플만 지우기 (샘플 계정·가계부·글은 그대로)
```

| 구분 | 내용 |
|---|---|
| 로그인 계정 | 아이디 `demo` / 비밀번호 `moi-sample-1234` (다른 샘플 사용자 `sample_*` 5명도 같은 비밀번호) |
| 사용자 데이터 | 가계부 약 4개월, 챌린지 6개(목표 금액·횟수, 진행 중·시작 전·종료)와 규칙 모임 3개, 성공 캘린더 기록(각자의 가계부로 계산, 일부 날짜는 미기록), 모임 글·댓글, 팔로우, 소비 MBTI 결과 |
| 공공데이터 자리 | 생필품 18개 가격(6회 조사), 가계동향(작년, 1~3인), 물가지수 25개월 |

- 날짜는 실행한 날 기준으로 만들어서 언제 실행해도 '이번 달' 화면이 채워집니다.
- 착한가격 가게는 만들지 않습니다. [실제 데이터 fixture](#실제-데이터-fixture-nf1303)를 `python -X utf8 manage.py loaddata good_price_shops`로 넣으세요. 예전 버전이 만든 예시 가게(이름 끝 `(예시)`)는 `load_sample`이나 `--clear`를 실행하면 지워집니다.
- 가격·통계 값은 **실제 값이 아닌 예시**입니다. 상품 제조사에는 `예시 상품`, 가계동향 출처에는 `샘플 데이터`가 붙습니다. 발표·배포 전에는 `--clear` 후 `collect_data`로 실제 데이터를 받으세요.

## 데이터 넣기

외부 API는 화면을 열 때 부르지 않습니다. **관리 명령어로 미리 받아 DB에 저장**하므로 빠르고, 발표 중 API가 멈춰도 괜찮습니다.

### 1. 키 신청과 넣을 곳 (`backend/.env`)

| 데이터 | 신청하는 곳 | `.env` 이름 | 없으면 |
|---|---|---|---|
| 참가격 생필품 가격 | [공공데이터포털 15158701](https://www.data.go.kr/data/15158701/openapi.do) 활용신청 (자동승인) | `DATA_GO_KR_KEY` (**일반 인증키 Decoding**) | 생필품 가격 화면이 비어 있음 |
| 한국은행 소비자물가지수 | [ECOS](https://ecos.bok.or.kr/api/) 인증키 신청 | `ECOS_API_KEY` | 나의 물가상승률 카드에 "데이터 없음" |
| 가계동향조사 | [KOSIS](https://kosis.kr/openapi/) 활용신청 | `KOSIS_API_KEY` | 또래 비교 카드에 "데이터 없음" |
| 착한가격업소 | 키 없음. [공공데이터포털 3045247](https://www.data.go.kr/data/3045247/fileData.do)에서 CSV 내려받기 | `backend/data/raw/`에 CSV 넣기 | 착한가격 화면이 비어 있음 |
| 매장 좌표 (소상공인시장진흥공단 상가(상권)정보) | 키 없음. [공공데이터포털 15083033](https://www.data.go.kr/data/15083033/fileData.do)에서 CSV 내려받기 | 주소를 맞춰 만든 좌표를 `backend/data/raw/store_coords.csv`에 넣기 (착한가격업소는 fixture에 들어 있음) | 좌표 없는 매장이 지도·현재 위치 검색에서 빠짐 |
| AI (MBTI 분석·글 관련성) | SSAFY GMS | `ai-proxy/.env`의 `AI_API_KEY` | AI 기능만 안내 문구 |

### 2. 받기

```powershell
python -X utf8 manage.py collect_data
```

한 번에 실행하는 순서: 기본 데이터 → 착한가격업소 CSV → 참가격 → 물가지수 → 가계동향. 키가 없거나 실패한 단계는 건너뛰고 끝에 결과를 보여 줍니다. 하나씩 실행할 수도 있습니다.

| 명령어 | 하는 일 | 저장 테이블 |
|---|---|---|
| `loaddata categories survey` | 카테고리 14종, 소비 MBTI 축 3개·문항 15개·유형 8개 | Category, SurveyAxis, SurveyQuestion, SpendingType |
| `import_shops [경로.csv] [--base-date 2026-09-30]` | 착한가격업소 CSV. 메뉴 가격이 범위면 낮은 값, '시가'면 제외. 다시 넣어도 중복 없음 | GoodPriceShop, ShopMenu |
| `fetch_prices [--weeks 4] [--dates 20261211] [--max-products 20] [--check]` | 판매점·상품·가격을 받아 **상품 × 매장 종류 × 조사일**로 요약. 매장별 가격은 상품마다 최근 조사일 2번만 남김 | Kind, Product, PriceSummary, Store, StoreProductPrice |
| `fetch_price_index [--months 25]` | 소비자물가지수 901Y009 월별 | PriceIndex |
| `fetch_household [--check]` | 가구원수별 월평균 지출 (1·2·3인, 묶음표에 있는 항목만) | HouseholdSpending |

- 참가격은 하루 호출 한도가 2,000회입니다. 가격 조회는 **상품 수 × 조사일 수**만큼 부르므로 상품 557개면 조사일 2~3번이 적당합니다.
- 받은 데이터를 fixture로 남기려면 `python -X utf8 manage.py dumpdata prices stats --indent 2 -o data_fixture.json` (PowerShell의 `>`는 글자가 깨질 수 있어 `-o`를 씁니다).

### 주변 절약 판매처의 좌표와 지도

- **참가격 판매점:** `python -X utf8 manage.py fetch_prices --stores-only`로 주소와 좌표만 받을 수 있습니다. 원본에 쓸 수 있는 좌표가 있는 곳은 방문할 수 있는 623곳 중 74곳뿐입니다(2026-12-21 확인). 나머지는 `backend/data/raw/store_coords.csv`(열: `entpId,위도,경도`)를 두고 다시 실행하면 채워집니다. 이 좌표도 착한가격업소처럼 판매점 주소를 상가(상권)정보([공공데이터포털 15083033](https://www.data.go.kr/data/15083033/fileData.do), 기준일 2026-09-30)와 맞춰 만듭니다.
- **착한가격업소:** 원본에는 좌표가 없어, 도로명주소를 상가(상권)정보와 맞춰 만든 좌표를 `good_price_shops` fixture에 넣어 두었습니다(12,934곳 중 12,837곳). 새 분기 CSV를 넣을 때는 `위도`, `경도` 열을 채워 `import_shops`로 넣습니다. 비워 두면 이미 저장된 좌표를 유지합니다.
- 좌표는 상가(상권)정보처럼 저장해도 되는 공공 데이터로 만듭니다. 좌표가 없는 곳은 위치 검색에서 빠지고, 화면에 빠진 수를 알려 줍니다.
- **지도:** `frontend/.env`의 `VITE_KAKAO_MAP_KEY`에 카카오맵 JavaScript 키를 넣으면 나옵니다. 비우면 목록만 나옵니다. 지역으로 찾을 때와 현재 위치로 찾을 때 모두 나오고, 좌표가 있는 결과가 없으면 나오지 않습니다. 지도가 나오면 그 주변(현재 위치로 찾으면 내 위치 주변)의 지도를 카카오 서버에서 받아 옵니다.
- 현재 위치는 브라우저 정책상 `localhost`나 HTTPS에서만 쓸 수 있습니다.

### 실제 데이터 fixture (NF1303)

CSV나 키 없이 바로 넣을 수 있게 실제 공공데이터를 fixture로 저장소에 넣어 두었습니다.

```powershell
python -X utf8 manage.py loaddata good_price_shops
```

| 파일 | 출처 · 기준일 · 이용 조건 | 원본 | 제외(사유) | 유효 |
|---|---|---|---|---|
| `prices/fixtures/good_price_shops.json` | 행정안전부 착한가격업소 현황 ([공공데이터포털 3045247](https://www.data.go.kr/data/3045247/fileData.do)), CSV `행정안전부_착한가격업소 현황_20260930.csv`, 기준일 2026-09-30, 분기 갱신, 이용허락범위 제한 없음 | 가게 12,935줄 | 1줄 (업소명·주소가 같은 중복) | **가게 12,934곳** |
| (같은 파일) | 위와 같음 | 메뉴 칸 26,260개 | 6개 (가격이 숫자가 아니거나 비어 있음) | **메뉴 26,254개** |
| (같은 파일, `latitude`·`longitude`) | 소상공인시장진흥공단 상가(상권)정보 ([공공데이터포털 15083033](https://www.data.go.kr/data/15083033/fileData.do)), 기준일 2026-09-30, 이용허락범위 제한 없음 | 가게 12,934곳 | 97곳 (자료에 같은 주소가 없거나 도로명주소가 아님) | **좌표 12,837곳** |

- 좌표는 시도·시군구·도로명·건물번호가 같은 건물의 값입니다. 같은 건물이 자료에 없는 513곳은 같은 도로의 가까운 건물(본번이 같거나 ±4번 이내) 값이라 조금 어긋날 수 있습니다.
- 500건 집계 단위는 **착한가격업소 가게**(12,934건)로 합니다. 메뉴는 가게에 딸린 값입니다.
- fixture에는 실제 가게만 있습니다. `load_sample`은 가게를 만들지 않고, fixture의 pk는 100001부터라 예전 예시 가게와도 겹치지 않습니다.
- 원본 CSV(`backend/data/raw/`)는 Git에 올리지 않습니다. 새 분기 자료가 나오면 `import_shops`로 넣은 뒤 fixture를 다시 만듭니다.

### 커뮤니티 fixture (F1303)

커뮤니티는 챌린지 게시판입니다. 예시 사용자·챌린지·멤버·게시글·댓글·좋아요·팔로우·일일 기록을 fixture로 넣어 두었습니다.

```powershell
python -X utf8 manage.py loaddata categories community_sample
```

- `challenges/fixtures/community_sample.json`: 사용자 6명, 챌린지 6개, 게시글 17개, 댓글 21개, 일일 기록 37개. **직접 지어낸 예시**이고 실제 사용자의 글이 아닙니다.
- 사용자(`moim_*`)는 로그인할 수 없습니다(쓸 수 없는 비밀번호, 이메일 없음). 화면을 보려면 가입하거나 [샘플 데이터](#샘플-데이터-화면-확인용)의 `demo`로 로그인하세요.
- pk는 100001부터라 직접 만든 데이터나 `load_sample`과 겹치지 않고, 다시 넣으면 처음 내용으로 돌아갑니다. 날짜는 2026년 11월~2027년 1월로 고정돼 있습니다.

### 3. 키를 받은 뒤 꼭 확인할 것

공개 문서만으로는 다음 값을 확인하지 못해서 **설정으로 바꿀 수 있게** 두었습니다. 처음 받을 때 `--check`로 응답을 보고, 다르면 `.env`만 고치면 됩니다.

| 확인할 것 | 지금 값 | 다르면 |
|---|---|---|
| 참가격 기능별 주소 | `getStoreInfoSvc`, `getProductInfoSvc`, `getProductPriceInfoSvc`, `getStandardInfoSvc` (없으면 `.do`를 붙여 다시 시도) | `PRICE_API_BASE`, 또는 `prices/client.py`의 `OPERATIONS` |
| 참가격 응답 태그 | `goodId`, `goodName`, `goodSmlclsCode`, `goodTotalCnt`, `goodTotalDivCode`, `entpId`, `entpName`, `entpTypeCode`, `goodPrice`, `goodDcYn`, `plusoneYn` (태그 이름 후보를 여러 개 둠) | `prices/client.py`의 `pick(...)` 후보에 추가 |
| 참가격 품목 이름 코드 | 기준정보 `classCode=AL` | `PRICE_KIND_CLASS_CODE` (못 찾으면 품목 이름이 '분류 코드'로 표시됨) |
| 매장 종류 | 판매점 업태 코드 → 없으면 **매장 이름으로 추정** (편의점 → SSM → 대형마트 → 백화점 → 시장 순서) | `prices/services.py`의 `STORE_TYPE_CODES`, `STORE_NAME_RULES` |
| KOSIS 가계동향 통계표 | `orgId=101`, `tblId=DT_1L9U105` (가구원수별 가구당 월평균 가계수지, 전국·1인이상), 분류·항목 `ALL`, 연간(`Y`) | `KOSIS_HOUSEHOLD_TBL_ID` 등 `KOSIS_HOUSEHOLD_*` |
| 통계 항목 ↔ 카테고리 묶음 | 음식·숙박 ↔ 외식·배달·카페, 식료품·비주류음료 ↔ 식료품, 가정용품·가사서비스 ↔ 생필품, 주거·수도·광열 ↔ 주거·공과금, 보건 ↔ 의료·병원, 교육, 교통, 통신, 오락·문화 (이름으로 찾음) | `stats/mapping.py` |
| 식당으로 볼 업종 | 한식, 중식, 경양식·일식, 일식, 양식, 기타외식업, 분식 (`기타요식업`은 대부분 카페·빵집이라 뺌) | `prices/services.py`의 `RESTAURANT_TYPES` |
| 화면의 업종 묶음 | 원본 업종을 화면에서만 묶음: 미용업·이용업 → 이·미용, 일식·양식, 기타요식업·베이커리 → 카페·빵집·기타 음식, 기타비요식업 → 기타 서비스 등. 새 분기 자료에 모르는 업종이 있으면 원본 이름 그대로 보임 | `prices/services.py`의 `BUSINESS_GROUPS` |

### 4. 출처 표시

화면마다 아래에 출처를 적어 두었습니다.

```
데이터 출처: 한국소비자원 참가격, 행정안전부 착한가격업소 현황(공공데이터포털),
한국은행 경제통계시스템(ECOS) 소비자물가지수, 국가데이터처 KOSIS 가계동향조사
```

> 소비 MBTI 8유형의 캐릭터 이름·설명은 `surveys/fixtures/survey.json`에 있습니다. 문구를 바꾸면 관리자 화면이나 fixture에서 고치고, 코드를 바꾸면 캐릭터 그림 파일 이름(`frontend/public/characters/`)과 `frontend/src/utils/mbti.js`의 목록도 함께 바꿔야 합니다.

## 배포

개발 서버(`runserver`, `npm run dev`)는 개발용입니다. 배포할 때는 아래만 바꾸면 됩니다.

AWS EC2 한 대에 올리는 순서와 설정 파일은 [deploy/README.md](deploy/README.md)에 있습니다.

**1. 백엔드 `.env`**

| 항목 | 값 |
|---|---|
| `DJANGO_DEBUG` | `False` (기본값도 False라 지우거나 False) |
| `DJANGO_SECRET_KEY` | 새로 만든 긴 무작위 값. 비어 있으면 서버가 시작되지 않습니다. `python -c "import secrets;print(secrets.token_urlsafe(50))"` |
| `DJANGO_ALLOWED_HOSTS` | API 도메인 (예: `api.moi.example.com`) |
| `CORS_ALLOWED_ORIGINS` | 화면 주소가 API와 다를 때 화면 주소 (예: `https://moi.example.com`) |
| `DJANGO_BEHIND_PROXY` | Nginx 등이 https 를 처리하면 `True` |
| `DJANGO_NUM_PROXIES` | 앞단 프록시 수 (기본 0, Nginx 한 대 뒤면 `1`). 호출 제한에 쓰는 접속 IP를 정하는 값이라, 프록시 뒤에서 0으로 두면 모든 사용자가 한 IP로 묶입니다 |

그다음 `python manage.py check --deploy`로 빠진 보안 설정을 확인하고, `python manage.py collectstatic`(관리자 화면용 파일)을 실행합니다. 앱 서버는 `gunicorn` 등으로 띄우고 `staticfiles/`는 웹 서버가 직접 내보내게 합니다. 프로필·게시판 사진(`backend/media/`)도 웹 서버가 `/media/` 주소로 내보내게 합니다 (Django는 `DEBUG`일 때만 내줍니다).

**2. 화면 빌드**

- 화면과 API를 같은 주소에서 내보내면(Nginx가 `/api`를 Django로 넘김) `frontend/.env`를 그대로 두고 `npm run build`
- 다른 주소면 `frontend/.env`의 `VITE_API_BASE=https://api.moi.example.com/api/v1`로 바꾼 뒤 `npm run build`

`dist/` 폴더를 정적 호스팅에 올립니다. 화면 주소로 바로 들어와도 열리도록 모든 경로를 `index.html`로 돌려 주는 설정(history fallback)이 필요합니다.

**3. 그 밖에**

- SQLite는 사용자가 적을 때만 쓰세요. 사용자가 많아지면 PostgreSQL로 바꾸는 것을 권합니다(챌린지 정원 잠금도 그대로 동작).
- AI 프록시는 외부에 열지 말고 백엔드 서버 안에서만(`127.0.0.1`) 접근하게 둡니다.
- 주변 절약 판매처 요청 주소에는 사용자 위치(`lat`, `lng`)와 내가 낸 금액(`my_price`)이 붙습니다. 개발 서버 로그에서는 가려지지만, 배포할 때는 웹 서버·앱 서버 접속 로그에서도 `/api/v1/nearby/`와 `/api/v1/saving-tips/`(금액만)의 쿼리를 빼야 합니다(예: Nginx `log_format`에서 `$request` 대신 `$request_method $uri`, gunicorn `--access-logformat`에서 `%(q)s`를 뺌).
- 발표·배포 전 샘플 데이터는 `python manage.py load_sample --clear`로 지웁니다. 시연용 샘플 계정은 남기고 가격·통계 예시만 지우려면 `collect_data`로 실제 데이터를 받은 뒤 `load_sample --clear-data`를 씁니다.

## 개발하며 배운 것

### 단계별로 한 일

| 단계 | 한 일 | 배운 것 |
|---|---|---|
| 기획·설계 (12회차) | 기획서, ERD, 화면 설계 ([12-pjt](https://lab.ssafy.com/hylee_12/12-pjt)) | 요구사항을 화면, 데이터 모델, API로 잇는 방법 |
| 기본 기능 | 회원, 가계부, 챌린지, 게시판, AI 연결 | 브라우저에 보이는 환경변수와 서버에만 둘 키의 차이 |
| 데이터 수집 | 참가격, 착한가격업소, 물가지수, 가계동향 | 출처, 기준일, 제외 기준을 남겨야 다시 만들 수 있다는 점 |
| 유저테스트 반영 (12/19 회의) | 시뮬레이션 통합, 간이 검사 15문항, 관련도 배지, 고정비 선택 | 기능을 더하는 것보다 합치고 줄이는 편이 쓰기 쉬울 때가 있다는 점 |
| 배포 | EC2, Nginx, HTTPS | 앱 코드뿐 아니라 웹 서버 로그에서도 개인정보를 지켜야 한다는 점 |

### 어려웠던 점과 해결

| 문제 | 원인 | 해결 |
|---|---|---|
| 거의 같은 가계부인데 AI 소비 유형이 바뀜 | 애매한 축까지 모두 AI가 골랐음 | 뚜렷한 축은 서버가 정하고, 애매한 축은 지난 결과를 유지 |
| 하루 결제 횟수를 줄였을 때 절약액이 크게 나옴 | 전체 평균 금액을 써서, 줄지 않는 날의 비싼 결제까지 섞임 | 줄인 날의 평균 금액과 실제로 줄어든 결제 수로 계산 |
| 가계동향조사에서 저장할 데이터가 없음 | 고른 통계표에 가구원 수 구분이 없었음 | 가구원수별 통계표(`DT_1L9U105`)로 교체 |
| 착한가격업소를 거리로 찾을 수 없음 | 원본에 좌표가 없음 | 상가(상권)정보의 주소와 맞춰 12,934곳 중 12,837곳의 좌표를 만듦 |
| 비밀번호를 바꿔도 다른 기기의 로그인이 유지됨 | 비밀번호를 바꿀 때 예전 토큰을 지우지 않았음 | 예전 토큰을 지우고 새 토큰을 발급해 다른 기기는 로그아웃 |
| 위치와 금액이 웹 서버 로그에 남을 수 있음 | HTTPS로 넘기는 설정 블록에 로그 보호가 없었음 | 인증서 발급 스크립트가 같은 로그 설정을 함께 넣게 함 |

### 느낀 점

분석 결과만 보여 주는 것보다 바로 실행할 방법과 챌린지를 함께 줘야 행동으로 이어진다고 느꼈습니다. AI에 모든 결정을 맡기지 않고, 서버가 계산한 근거를 쉬운 말로 전하게 하는 편이 더 믿을 만했습니다.

- **이혜영:** 절약 시뮬레이션, 규칙 챌린지와 성공 캘린더, AI 챌린지 추천, 주변 절약 판매처, 배포를 맡았습니다.
  - **어려웠던 점:** 하루 결제 횟수를 줄였을 때의 절약액이 실제보다 크게 나왔습니다. 전체 평균 금액을 써서 줄지 않는 날의 비싼 결제까지 섞인 것이 원인이었습니다. 줄인 날의 평균 금액과 실제로 줄어든 결제 수로 계산하도록 고쳤습니다.
  - **새로 배운 것:** 금액은 서버가 계산하고, AI에는 계산한 결과를 주어 고르고 설명하게 하는 역할 분담을 배웠습니다. 이렇게 하면 화면에 나온 숫자가 어디에서 나왔는지 확인할 수 있습니다.
  - **느낀 점:** 지출 비중을 보여 주는 것만으로는 다음에 무엇을 바꿀지 정하기 어렵다고 느꼈습니다. 줄일 항목을 찾고, 아낄 금액을 계산하고, 실천한 결과까지 확인할 수 있어야 분석이 행동으로 이어진다고 생각합니다.
- **최준혁:** 회원, 소비 MBTI, 챌린지 게시판을 맡아 화면과 서버를 함께 만들었습니다.
  - **어려웠던 점:** 착한가격업소 데이터에는 좌표가 없어 지도에 표시할 수 없었습니다. 다른 공공데이터와 주소를 맞춰 12,837곳의 좌표를 채우면서, 데이터는 받는 것보다 쓸 수 있게 다듬는 일이 더 어렵다는 것을 알았습니다.
  - **새로 배운 것:** 화면에서 입력을 막아도 서버에서 다시 확인해야 한다는 것을 배웠습니다. 비공개 챌린지가 보이거나 비밀번호를 바꿔도 다른 기기의 로그인이 유지되는 문제를 고치면서, 기능이 동작하는 것과 안전한 것은 다르다고 느꼈습니다.
  - **협업:** 팀원과 의견 충돌이 있었지만, 대화로 모두 잘 해결했습니다.
  - **느낀 점:** 유저테스트 의견을 반영해 두 시뮬레이션 화면을 하나로 합치고 검사 문항을 15개로 줄였습니다. 기능을 더하는 것만큼 쓰기 쉽게 줄이는 일도 중요하다고 느꼈습니다. 다음에는 더 일찍 사용자에게 보여 주고 의견을 받고 싶습니다.

## 추후 (기능 목록의 [추후])

- 챗봇으로 마음에 드는 챌린지가 나오도록 조율 → 지금은 AI 챌린지 추천(`coach`)이 버튼 한 번으로 추천까지 함. 대화로 챌린지 초안을 만들어 주는 도구를 더하면 됨 (생성은 사용자가 확인 버튼으로)
- AI가 추천하는 방향으로 챌린지 세부 추천 → `challenges/services.py`의 `recommend`에 더합니다.
