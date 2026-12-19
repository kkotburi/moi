import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ user: { household_size: 1 }, isLoggedIn: true }) }))
vi.mock('@/api/ledger', () => ({ fetchSummary: vi.fn(), fetchBenchmark: vi.fn(), fetchInflation: vi.fn() }))

const { fetchSummary, fetchBenchmark, fetchInflation } = await import('@/api/ledger')
const { default: PeriodPicker } = await import('@/components/PeriodPicker.vue')
const { default: AnalysisView } = await import('@/views/AnalysisView.vue')
const { firstDayOfMonth, today } = await import('@/utils/format')

const stubs = { RouterLink: { template: '<a><slot /></a>' } }

describe('기간 선택: 보고 있는 기간을 크게 표시', () => {
  it("올해 기간은 '12월 1일 ~ 12월 20일 · 20일'처럼, 해가 다르면 연도까지", () => {
    const year = today().slice(0, 4)
    const w = mount(PeriodPicker, { props: { start: `${year}-12-01`, end: `${year}-12-20` } })
    expect(w.get('[data-test=period-label]').text()).toBe('12월 1일 ~ 12월 20일 · 20일')
    const w2 = mount(PeriodPicker, { props: { start: '2025-12-25', end: '2026-01-03' } })
    expect(w2.get('[data-test=period-label]').text()).toBe('2025년 12월 25일 ~ 2026년 1월 3일 · 10일')
  })
})

describe('소비 분석', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchSummary.mockResolvedValue({ data: { total: 100000, days: 20, count: 5, impulse_amount: 0, by_category: [] } })
    fetchBenchmark.mockResolvedValue({ data: { available: false, message: '' } })
  })

  it("기본 기간은 '이번 달'이고, 나의 물가상승률을 한 문장으로 풀어 줌", async () => {
    fetchInflation.mockResolvedValue({ data: {
      available: true, base_month: '2026-11', overall_rate: 0.018, my_rate: 0.021, groups: [],
    } })
    const w = mount(AnalysisView, { global: { stubs } })
    await flushPromises()
    expect(fetchSummary.mock.calls[0][0]).toEqual({ start: firstDayOfMonth(), end: today() })
    expect(w.get('[data-test=inflation-sentence]').text()).toBe(
      '내가 돈을 쓰는 곳 기준으로, 물가가 1년 전보다 2.1% 올랐어요. 1년 전에 1만 원이던 소비가 지금은 약 10,210원이에요. 전체 물가보다 더 많이 올랐어요.',
    )
  })

  it('기록이 없어 내 물가가 없으면 문장을 보이지 않음', async () => {
    fetchInflation.mockResolvedValue({ data: { available: true, base_month: '2026-11', overall_rate: 0.018, my_rate: null, groups: [] } })
    const w = mount(AnalysisView, { global: { stubs } })
    await flushPromises()
    expect(w.find('[data-test=inflation-sentence]').exists()).toBe(false)
  })
})
