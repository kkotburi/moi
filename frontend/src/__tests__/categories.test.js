import { describe, expect, it } from 'vitest'
import { isReducible } from '@/utils/categories'

// 줄이기 대상: 고정비(사용자 설정, 기본 주거·공과금·통신·보험·구독·교육)와 의료·병원은 뺌
describe('isReducible', () => {
  it('기본 고정비와 의료·병원은 빼고, 고정비를 비워도 의료·병원은 늘 뺌', () => {
    expect(['food', 'housing', 'telecom', 'subscription', 'education', 'medical'].map((c) => isReducible(c, null)))
      .toEqual([true, false, false, false, false, false])
    const user = { fixed_cost_codes: [] }
    expect(['housing', 'medical'].map((c) => isReducible(c, user))).toEqual([true, false])
  })
})
