import { won } from '@/utils/format'

// 시뮬레이션 화면들이 같이 쓰는 규칙 이름과 문구 (금액 계산은 서버가 함)
export const RULES = [
  { type: 'max_unit_price', label: '한 번에 쓰는 돈 줄이기', unit: '원', hint: '사는 횟수는 그대로, 비싼 것을 더 싼 것으로' },
  { type: 'max_count', label: '사는 횟수 줄이기', unit: '회', hint: '하루에 몇 번까지 살지 정하기 (0회는 아예 안 사는 날)' },
  { type: 'max_daily_amount', label: '하루 지출 한도 정하기', unit: '원', hint: '몇 번을 사든 하루 합계가 정한 돈을 넘지 않게' },
]
export const ruleOf = (type) => RULES.find((r) => r.type === type)

// 목표 문장의 세 부분: '결제 1건 [3,000원] 이하', '하루 결제 [1회] 이하', '매일 [결제 없는 날]'
export function goalParts(type, value) {
  if (type === 'max_count') return value === 0 ? ['매일', '결제 없는 날', ''] : ['하루 결제', `${value}회`, '이하']
  return [type === 'max_unit_price' ? '결제 1건' : '하루 지출', won(value), '이하']
}
export const goalText = (type, value) => goalParts(type, value).filter(Boolean).join(' ')

// 하루 1건이 안 되면 '하루 0.77건'보다 '주 5.4건'이 와닿음
export const frequencyText = (baseline) =>
  baseline.daily_count > 0 && baseline.daily_count < 1 ? `주 ${baseline.weekly_count}건` : `하루 ${baseline.daily_count}건`

// 범위의 가운데 값 (단위에 맞춤)
export const middleOf = (r) => r.min + Math.floor(Math.floor((r.max - r.min) / r.step) / 2) * r.step
// 직접 쓴 값을 범위 안, 단위에 맞게 고침
export function snapTo(r, n) {
  if (!Number.isFinite(n)) return middleOf(r)
  return Math.min(r.max, Math.max(r.min, r.min + Math.round((n - r.min) / r.step) * r.step))
}

// 대체 비용 직접 입력의 최대 (서버 challenges/rules.py 의 MAX_SUBSTITUTE_COST)
export const MAX_SUBSTITUTE_COST = 1000000
