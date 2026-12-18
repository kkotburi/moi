import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

vi.mock('vue-router', () => ({ useRoute: () => ({ query: {} }) }))
vi.mock('@/api/ledger', () => ({ fetchCategories: vi.fn() }))
vi.mock('@/api/challenges', () => ({ previewRule: vi.fn(), fetchChallenges: vi.fn() }))

const { fetchCategories } = await import('@/api/ledger')
const { previewRule, fetchChallenges } = await import('@/api/challenges')
const { default: ChallengePlanView } = await import('@/views/ChallengePlanView.vue')

const CATEGORIES = [{ id: 1, code: 'eating_out', name: '외식' }, { id: 4, code: 'cafe', name: '카페·간식' }]
const RANGES = {
  max_unit_price: { available: true, min: 100, max: 4900, step: 100 },
  max_count: { available: true, min: 0, max: 1, step: 1 },
  max_daily_amount: { available: true, min: 0, max: 9000, step: 1000 },
}
const base = (extra = {}) => ({
  category: { id: 4, code: 'cafe', name: '카페·간식' }, start: '2026-12-01', end: '2026-12-17', days: 17,
  baseline: { source: 'ledger', basis_label: '카페·간식 가계부 기준', base_cost: 170000, count: 34, unit_price: 5000, daily_count: 2, active_days: 17 },
  ranges: RANGES, result: null,
  comparison: { available: false, message: '이 카테고리만 따로 비교할 통계가 없어요.' },
  ...extra,
})
const withResult = (value, expected) => ({
  data: base({
    result: {
      rule_type: 'max_unit_price', rule_value: value, rule_text: `카페·간식 결제 1건 ${value}원 이하`,
      base_cost: 170000, expected_cost: expected, saving: 170000 - expected, saving_rate: (170000 - expected) / 170000,
      monthly_saving: 0, yearly_saving: 0, assumption: '가정',
    },
  }),
})

async function render() {
  const w = mount(ChallengePlanView, {
    global: { stubs: { RouterLink: { template: '<a><slot /></a>' }, ChallengeCard: true } },
  })
  await flushPromises()
  return w
}

describe('챌린지 시뮬레이션', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.useRealTimers()
    fetchCategories.mockResolvedValue({ data: CATEGORIES })
    fetchChallenges.mockResolvedValue({ data: { results: [] } })
  })

  it('카페·간식을 기본으로 기준 데이터를 받고, 첫 규칙의 가운데 값으로 서버에 계산을 요청함', async () => {
    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(withResult(2500, 85000))
    const w = await render()
    expect(previewRule.mock.calls[0][0]).toMatchObject({ category: 4 })
    expect(previewRule.mock.calls[0][0]).not.toHaveProperty('rule_type')
    expect(previewRule.mock.calls[1][0]).toMatchObject({ category: 4, rule_type: 'max_unit_price', rule_value: 2500 })
    expect(w.get('[data-test=base-cost]').text()).toBe('170,000원')
    expect(w.get('[data-test=saving]').text()).toBe('85,000원')
    expect(w.get('[data-test=no-comparison]').text()).toContain('비교할 통계가 없어요')
  })

  it('슬라이더를 움직이면 지난 결과를 지우고 잠시 뒤 한 번만 다시 계산함', async () => {
    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(withResult(2500, 85000))
    const w = await render()
    vi.useFakeTimers()
    previewRule.mockResolvedValueOnce(withResult(3000, 102000))
    const slider = w.get('input[type=range]')
    await slider.setValue(2800)
    await slider.setValue(3000)
    expect(w.find('[data-test=saving]').exists()).toBe(false)
    expect(previewRule).toHaveBeenCalledTimes(2)
    vi.advanceTimersByTime(300)
    await flushPromises()
    expect(previewRule).toHaveBeenCalledTimes(3)
    expect(previewRule.mock.calls[2][0]).toMatchObject({ rule_type: 'max_unit_price', rule_value: 3000 })
    expect(w.get('[data-test=saving]').text()).toBe('68,000원')
  })

  it('기록이 없으면 규칙을 막고 간편 입력으로 바꾸면 quick 값을 보냄', async () => {
    const reason = '이 기간에 이 카테고리 결제 기록이 없어요. 간편 입력으로 계산해 보세요.'
    const off = { available: false, reason }
    previewRule.mockResolvedValueOnce({
      data: base({
        baseline: { ...base().baseline, base_cost: 0, count: 0, unit_price: null, daily_count: 0 },
        ranges: { max_unit_price: off, max_count: off, max_daily_amount: off },
      }),
    })
    const w = await render()
    expect(previewRule).toHaveBeenCalledTimes(1) // 규칙을 고를 수 없으니 결과 요청은 없음
    expect(w.get('[data-test=rule-max_count]').attributes('disabled')).toBeDefined()
    expect(w.text()).toContain(reason)

    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(withResult(2500, 85000))
    await w.findAll('button').find((b) => b.text() === '간편 입력으로 계산하기').trigger('click')
    await flushPromises()
    expect(previewRule.mock.calls[1][0].quick).toEqual({ daily_count: '1.0', unit_price: 5000 })
  })
})
