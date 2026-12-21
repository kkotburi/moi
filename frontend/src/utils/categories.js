// 카테고리 성격 (백엔드 ledger/patterns.py 의 DEFAULT_FIXED_COST_CODES·fixed_cost_codes 와 같게 유지)

// 고정비: 매달 정해진 금액이 나가서 결제 습관(횟수·건당 가격)으로는 줄지 않음.
// 요금제·계약을 바꿔야 줄어드므로 줄이기 추천·시뮬레이션·챌린지 규칙 대상에서 뺌.
// 사용자가 가계부에서 직접 고름 (user.fixed_cost_codes). 고르기 전·로그인 전에는 기본값
export const DEFAULT_FIXED_COST_CODES = ['subscription', 'telecom']

export const fixedCodesOf = (user) => user?.fixed_cost_codes ?? DEFAULT_FIXED_COST_CODES

export const isFixedCost = (code, user) => fixedCodesOf(user).includes(code)

// 주변 절약 판매처(/nearby)에서 비교할 수 있는 카테고리 → 처음에 고를 탭·업종.
// 업종 이름은 백엔드 prices/services.py 의 BUSINESS_GROUPS 와 같아야 함
const NEARBY_QUERY = {
  groceries: { tab: 'product' },
  eating_out: { tab: 'shop' },
  cafe: { tab: 'shop', business_type: '카페·빵집·기타 음식' },
  shopping: { tab: 'shop', business_type: '이·미용' },
}
export const nearbyQueryOf = (code) => NEARBY_QUERY[code]
