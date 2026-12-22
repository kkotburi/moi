import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

vi.mock('@/api/prices', () => ({ fetchSavingTips: vi.fn(), fetchShopFilters: vi.fn() }))
const { fetchSavingTips, fetchShopFilters } = await import('@/api/prices')
const { default: SimulationTips } = await import('@/components/SimulationTips.vue')

const shops = (extra = {}) => ({
  source: '행정안전부 착한가격업소 현황', base_date: '2026-09-30', need_region: false, max_price: 3100, total: 5, count: 1,
  items: [{ shop_id: 1, name: '커피마을', business_group: '카페·빵집·기타 음식', address: '포항시 1', menu_name: '아메리카노', price: 1000 }], ...extra,
})
const products = (purpose) => ({
  source: '한국소비자원 참가격', surveyed_on: '2026-12-04', purpose,
  items: [{ kind: '라면', product_id: 3, name: '삼양라면(5개입)', price: 3080, store_type_display: '대형마트', store_count: 125,
    unit_label: '1개', unit_price: 616, typical_unit_price: 810, compared: 10, diff_rate: 0.24 }],
})
async function render(props = {}) {
  const w = mount(SimulationTips, {
    props: { category: { code: 'cafe', name: '카페·간식' }, price: 3100, isTarget: true, ...props },
    global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } },
  })
  await flushPromises()
  return w
}

describe('시뮬레이션의 실제 절약 방법', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.useRealTimers()
    localStorage.clear()
    fetchShopFilters.mockResolvedValue({ data: { sido: ['경상북도'], sigungu: ['포항시'] } })
  })

  it('지역을 고르면 저장하고, 가게를 출처·기준일과 함께 보여 줌', async () => {
    fetchSavingTips.mockResolvedValue({ data: { shops: shops({ need_region: true, total: 0, count: 0, items: [], base_date: null }), products: null } })
    const w = await render()
    expect(fetchSavingTips).toHaveBeenCalledWith({ category: 'cafe', my_price: 3100 })
    expect(w.get('[data-test=tip-need-region]').text()).toContain('목표인 3,100원 이하')
    await w.get('[data-test=tip-sido]').setValue('경상북도')
    await flushPromises()
    fetchSavingTips.mockResolvedValue({ data: { shops: shops(), products: null } })
    await w.get('[data-test=tip-sigungu]').setValue('포항시')
    await flushPromises()
    expect(fetchSavingTips).toHaveBeenLastCalledWith({ category: 'cafe', my_price: 3100, sido: '경상북도', sigungu: '포항시' })
    expect(JSON.parse(localStorage.getItem('moi-nearby-region'))).toEqual({ sido: '경상북도', sigungu: '포항시' })
    const text = w.get('[data-test=tip-shops]').text()
    for (const part of ['아메리카노', '1,000원', '커피마을', '착한가격업소 현황 · 2026-09-30 기준']) expect(text).toContain(part)
  })

  it('조건에 맞는 곳이 없을 때와 등록된 곳이 없을 때를 나눠 알림', async () => {
    fetchSavingTips.mockResolvedValue({ data: { shops: shops({ count: 0, items: [] }), products: null } })
    expect((await render({ isTarget: false })).get('[data-test=tip-no-shop]').text()).toContain('평소 1건 평균인 3,100원 이하인 곳이 없어요')
    fetchSavingTips.mockResolvedValue({ data: { shops: shops({ total: 0, count: 0, items: [] }), products: null } })
    expect((await render()).get('[data-test=tip-no-shop]').text()).toContain('착한가격업소가 없어요')
  })

  it('상품은 단위가격과 조사일을, 집에서 먹는 상품은 한 끼 비용이 아니라는 안내를 보여 줌', async () => {
    fetchSavingTips.mockResolvedValue({ data: { shops: null, products: products('home') } })
    const text = (await render()).get('[data-test=tip-products]').text()
    for (const part of ['1개당 616원', '중간값 810원보다 24% 싸요', '참가격 · 2026-12-04', '위 계산에는 넣지 않았어요']) expect(text).toContain(part)
    fetchSavingTips.mockResolvedValue({ data: { shops: null, products: products('same') } })
    expect((await render()).text()).toContain('자주 사는 품목에서')
  })

  it('보여 줄 것이 없는 카테고리면 칸을 숨기고, 금액이 바뀌면 한 번만 다시 찾음', async () => {
    fetchSavingTips.mockResolvedValue({ data: { shops: null, products: null } })
    const w = await render()
    expect(w.find('[data-test=tips]').exists()).toBe(false)
    vi.useFakeTimers()
    await w.setProps({ price: 3000 })
    await w.setProps({ price: 2900 })
    vi.advanceTimersByTime(400)
    expect(fetchSavingTips).toHaveBeenCalledTimes(2)
    expect(fetchSavingTips.mock.calls[1][0].my_price).toBe(2900)
  })
})
