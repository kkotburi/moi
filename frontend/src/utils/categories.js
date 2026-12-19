// 카테고리 성격 (백엔드 ledger/patterns.py 의 FIXED_COST_CODES 와 같게 유지)

// 고정비: 매달 정해진 금액이 나가서 결제 습관(횟수·건당 가격)으로는 줄지 않음.
// 요금제·구독을 바꿔야 줄어드므로 시뮬레이션·챌린지 규칙 대상에서 뺌
export const FIXED_COST_CODES = ['telecom', 'subscription']

export const isFixedCost = (code) => FIXED_COST_CODES.includes(code)
