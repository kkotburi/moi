import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ user: { household_size: 1 }, isLoggedIn: true }) }))
vi.mock('@/api/ledger', () => ({ fetchSummary: vi.fn(), fetchBenchmark: vi.fn(), fetchInflation: vi.fn() }))
vi.mock('@/api/prices', () => ({ fetchShopFilters: vi.fn(), fetchShops: vi.fn() }))

const { fetchSummary, fetchBenchmark, fetchInflation } = await import('@/api/ledger')
const { fetchShopFilters, fetchShops } = await import('@/api/prices')
const { default: PeriodPicker } = await import('@/components/PeriodPicker.vue')
const { default: AnalysisView } = await import('@/views/AnalysisView.vue')
const { default: ShopListView } = await import('@/views/ShopListView.vue')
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

  it("같은 인원 가구와 비교할 때, 기록이 없는 곳은 '-100%'가 아니라 '기록 없음'으로 보임", async () => {
    fetchInflation.mockResolvedValue({ data: { available: false, message: '' } })
    fetchBenchmark.mockResolvedValue({ data: { available: true, year: 2025, household_size: 1, source: '', excluded_categories: [], groups: [
      { key: 'telecom', label: '통신', my_monthly: 0, average: 90000, diff_rate: -1 },
      { key: 'transport', label: '교통', my_monthly: 95000, average: 190000, diff_rate: -0.5 }] } })
    const w = mount(AnalysisView, { global: { stubs } })
    await flushPromises()
    expect(w.get('[data-test=bench-title]').text()).toBe('같은 1인 가구와 비교')
    expect(w.findAll('[data-test=no-record]')).toHaveLength(1)
    expect(w.text()).not.toContain('-100')
    expect(w.text()).toContain('-50.0%')
  })

  it('고정비만 빼고 생필품도 똑같이 줄여보기로 안내함', async () => {
    fetchInflation.mockResolvedValue({ data: { available: false, message: '' } })
    const row = (category, code, name, amount) => ({ category, code, name, amount, ratio: 0.2, color: '#000' })
    fetchSummary.mockResolvedValue({ data: { total: 100000, days: 20, count: 5, impulse_amount: 0, by_category: [
      row(6, 'telecom', '통신', 50000), row(3, 'groceries', '생필품', 30000), row(1, 'eating_out', '외식', 20000)] } })
    const w = mount(AnalysisView, { global: { stubs } })
    await flushPromises()
    expect(w.get('[data-test=reduce]').findAll('a').map((a) => a.text())).toEqual(['생필품 줄여보기', '외식 줄여보기'])
  })

  it('가격을 비교할 수 있는 카테고리만 많이 쓴 순서로 2개까지 주변 절약 판매처로 안내함', async () => {
    fetchInflation.mockResolvedValue({ data: { available: false, message: '' } })
    const row = (code, name, amount) => ({ category: code, code, name, amount, ratio: 0.2, color: '#000' })
    const summary = (rows) => ({ data: { total: 1, days: 20, count: 5, impulse_amount: 0, by_category: rows } })
    fetchSummary.mockResolvedValue(summary([
      row('delivery', '배달', 90000), row('groceries', '생필품', 30000), row('cafe', '카페·간식', 40000), row('eating_out', '외식', 20000)]))
    const link = { props: ['to'], template: '<a :data-to="JSON.stringify(to)"><slot /></a>' }
    const w = mount(AnalysisView, { global: { stubs: { RouterLink: link } } })
    await flushPromises()
    const links = w.get('[data-test=nearby-card]').findAll('a')
    expect(links.map((a) => a.text())).toEqual(['카페·간식 40,000원 · 싼 곳 찾기', '생필품 30,000원 · 싼 곳 찾기'])
    expect(JSON.parse(links[0].attributes('data-to')).query).toEqual({ tab: 'shop', business_type: '카페·빵집·기타 음식' })
    fetchSummary.mockResolvedValue(summary([row('delivery', '배달', 90000)]))
    const w2 = mount(AnalysisView, { global: { stubs } })
    await flushPromises()
    expect(w2.find('[data-test=nearby-card]').exists()).toBe(false)
  })

  it('기록이 없어 내 물가가 없으면 문장을 보이지 않음', async () => {
    fetchInflation.mockResolvedValue({ data: { available: true, base_month: '2026-11', overall_rate: 0.018, my_rate: null, groups: [] } })
    const w = mount(AnalysisView, { global: { stubs } })
    await flushPromises()
    expect(w.find('[data-test=inflation-sentence]').exists()).toBe(false)
  })
})

describe('착한가격: 시·도 드롭다운', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
    fetchShopFilters.mockResolvedValue({ data: { sido: ['경상북도', '대구광역시', '서울특별시'], sigungu: [], business_type: [] } })
    fetchShops.mockResolvedValue({ data: { results: [], next: null, previous: null, count: 0 } })
  })

  it('시·도를 하나 골라 요청하고, 고른 값을 기억함', async () => {
    const w = mount(ShopListView, { global: { stubs } })
    await flushPromises()
    expect(fetchShops.mock.calls.at(-1)[0]).not.toHaveProperty('sido') // 처음에는 전국
    expect(w.get('[data-test=sido]').element.value).toBe('')
    expect(fetchShops.mock.calls.at(-1)[0]).not.toHaveProperty('restaurant') // 기본은 식당만이 아니라 전체 업종
    expect(w.get('[data-test=business-type]').find('option').text()).toBe('전체 업종')
    await w.get('[data-test=sido]').setValue('서울특별시')
    await flushPromises()
    expect(fetchShops.mock.calls.at(-1)[0]).toMatchObject({ sido: '서울특별시', page: 1 })
    expect(JSON.parse(localStorage.getItem('moi-shop-sido'))).toBe('서울특별시')
    await w.get('[data-test=sido]').setValue('')
    await flushPromises()
    expect(fetchShops.mock.calls.at(-1)[0]).not.toHaveProperty('sido') // 전체 시·도
  })

  it('예전에 칩으로 여러 개 저장한 값은 첫 번째 시·도로 바꿔 씀', async () => {
    localStorage.setItem('moi-shop-sido', JSON.stringify(['대구광역시', '경상북도']))
    mount(ShopListView, { global: { stubs } })
    await flushPromises()
    expect(fetchShops.mock.calls.at(-1)[0]).toMatchObject({ sido: '대구광역시' })
  })
})
