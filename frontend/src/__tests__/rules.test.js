import { describe, expect, it } from 'vitest'
import { ruleHow, ruleWhat } from '@/utils/rules'

const rule = (rule_type, rule_value, extra = {}) => {
  const texts = {
    max_unit_price: `카페·간식 결제 1건 ${rule_value.toLocaleString('ko-KR')}원 이하`,
    max_count: rule_value === 0 ? '카페·간식 결제 없는 날' : `카페·간식 하루 ${rule_value}회 이하`,
    max_daily_amount: `카페·간식 하루 ${rule_value.toLocaleString('ko-KR')}원 이하`,
  }
  return { category_name: '카페·간식', rule_type, rule_value, rule_text: texts[rule_type], what: texts[rule_type], ...extra }
}

describe('규칙 챌린지 문구 나누기', () => {
  it('규칙 문구로 채운 무엇을은 카테고리와 행동만, 얼마나는 기준값만', () => {
    expect(ruleWhat(rule('max_unit_price', 3000))).toBe('카페·간식 결제 1건 가격')
    expect(ruleHow(rule('max_unit_price', 3000))).toBe('1건 3,000원 이하')
    expect(ruleHow(rule('max_count', 0))).toBe('결제 없는 날')
    expect(ruleHow(rule('max_count', 2))).toBe('하루 2회 이하')
    expect(ruleHow(rule('max_daily_amount', 10000))).toBe('하루 10,000원 이하')
  })

  it('직접 쓴 무엇을은 그대로, 규칙이 없으면 얼마나는 빈 값', () => {
    expect(ruleWhat(rule('max_unit_price', 3000, { what: '아메리카노만 마시기' }))).toBe('아메리카노만 마시기')
    expect(ruleHow({ what: '카페', rule_type: '' })).toBe('')
  })
})
