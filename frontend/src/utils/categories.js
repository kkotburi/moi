// 카테고리 성격 (백엔드 ledger/patterns.py 의 DEFAULT_FIXED_COST_CODES·fixed_cost_codes 와 같게 유지)

// 고정비: 매달 정해진 금액이 나가서 결제 습관(횟수·건당 가격)으로는 줄지 않음.
// 요금제·계약을 바꿔야 줄어드므로 줄이기 추천·시뮬레이션·챌린지 규칙 대상에서 뺌.
// 사용자가 가계부에서 직접 고름 (user.fixed_cost_codes). 고르기 전·로그인 전에는 기본값
export const DEFAULT_FIXED_COST_CODES = ['housing', 'subscription', 'telecom', 'education']

export const fixedCodesOf = (user) => user?.fixed_cost_codes ?? DEFAULT_FIXED_COST_CODES

export const isFixedCost = (code, user) => fixedCodesOf(user).includes(code)

// 줄이지 않는 지출 (백엔드 ESSENTIAL_CODES): 의료·병원처럼 아끼라고 하면 안 되는 카테고리. 고정비 설정과 상관없이 늘 뺌
export const ESSENTIAL_CODES = ['medical']

export const isEssential = (code) => ESSENTIAL_CODES.includes(code)

// 줄이기 추천·시뮬레이션·규칙 챌린지 대상인지 (고정비도, 줄이지 않는 지출도 아님)
export const isReducible = (code, user) => !isFixedCost(code, user) && !isEssential(code)

// 주변 절약 판매처(/nearby)에서 비교할 수 있는 카테고리 → 처음에 고를 탭·업종.
// 업종 이름은 백엔드 prices/services.py 의 BUSINESS_GROUPS 와 같아야 함
const NEARBY_QUERY = {
  food: { tab: 'product' }, // 참가격 조사 상품은 라면·우유·계란·쌀 같은 식료품이 많음
  groceries: { tab: 'product' },
  eating_out: { tab: 'shop' },
  cafe: { tab: 'shop', business_type: '카페·빵집·기타 음식' },
  shopping: { tab: 'shop', business_type: '이·미용' },
}
export const nearbyQueryOf = (code) => NEARBY_QUERY[code]
