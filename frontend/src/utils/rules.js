import { won } from '@/utils/format'

// 규칙 챌린지의 '무엇을'(행동)과 '얼마나'(기준값)를 나눠 보여 줌
// 백엔드 challenges/rules.py 의 rule_text 와 같은 표현을 씀
const PARTS = {
  max_unit_price: { what: '결제 1건 가격', how: (v) => `1건 ${won(v)} 이하` },
  max_count: { what: '하루 결제 횟수', how: (v) => (v === 0 ? '결제 없는 날' : `하루 ${v}회 이하`) },
  max_daily_amount: { what: '하루 지출', how: (v) => `하루 ${won(v)} 이하` },
}

// 규칙 문구로 자동 채운 '무엇을'이면 카테고리 + 행동만, 직접 쓴 '무엇을'이면 그대로
export function ruleWhat(challenge) {
  const part = PARTS[challenge.rule_type]
  if (!part || challenge.what !== challenge.rule_text) return challenge.what
  return `${challenge.category_name} ${part.what}`
}

export function ruleHow(challenge) {
  const part = PARTS[challenge.rule_type]
  return part ? part.how(Number(challenge.rule_value)) : ''
}
