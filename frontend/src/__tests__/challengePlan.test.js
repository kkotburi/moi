import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const route = { query: {} }
vi.mock('vue-router', () => ({ useRoute: () => route }))
const auth = { user: null }
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/api/ledger', () => ({ fetchCategories: vi.fn() }))
vi.mock('@/api/challenges', () => ({ previewRule: vi.fn(), compareRules: vi.fn(), fetchChallenges: vi.fn() }))
vi.mock('@/api/prices', () => ({ fetchSavingTips: vi.fn(), fetchShopFilters: vi.fn() }))

const { fetchCategories } = await import('@/api/ledger')
const { previewRule, compareRules, fetchChallenges } = await import('@/api/challenges')
const { fetchSavingTips } = await import('@/api/prices')
const { default: ChallengePlanView } = await import('@/views/ChallengePlanView.vue')

const CATEGORIES = [{ id: 1, code: 'eating_out', name: '외식' }, { id: 4, code: 'cafe', name: '카페·간식' }, { id: 6, code: 'telecom', name: '통신' }]
const RANGES = {
  max_unit_price: { available: true, min: 100, max: 4900, step: 100 },
  max_count: { available: true, min: 0, max: 1, step: 1 },
  max_daily_amount: { available: true, min: 0, max: 9000, step: 100 },
}
const base = (extra = {}) => ({
  category: { id: 4, code: 'cafe', name: '카페·간식' }, start: '2026-12-01', end: '2026-12-17', days: 17,
  baseline: { source: 'ledger', basis_label: '카페·간식 가계부 기준', base_cost: 170000, count: 34, unit_price: 5000, daily_count: 2, weekly_count: 14, active_days: 17, active_day_average: 10000 },
  requested_days: 17, effective_days: 17, chart: null, data_quality: { level: 'good', warnings: [] },
  substitute_defaults: [{ category: '카페·간식', label: '집에서 타 먹는 커피·간식', unit_cost: 500 }],
  ranges: RANGES, result: null,
  comparison: { available: false, message: '이 카테고리만 따로 비교할 통계가 없어요.' },
  ...extra,
})
const withResult = (value, expected) => ({
  data: base({
    result: {
      rule_type: 'max_unit_price', rule_value: value, rule_text: `카페·간식 결제 1건 ${value}원 이하`,
      base_cost: 170000, spent_cost: expected, gross_saving: 170000 - expected, substitute: null, expected_cost: expected, saving: 170000 - expected, saving_rate: (170000 - expected) / 170000,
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

describe('시뮬레이션 (규칙)', () => {
  beforeEach(() => {
    auth.user = null // 고정비 기본값(통신·구독)
    route.query = { category: '4' } // 카페·간식 하나로 시작 (주소에 없으면 전체)
    vi.clearAllMocks()
    vi.useRealTimers()
    fetchCategories.mockResolvedValue({ data: CATEGORIES })
    fetchChallenges.mockResolvedValue({ data: { results: [] } })
    compareRules.mockResolvedValue({ data: { days: 17, candidates: [] } })
    fetchSavingTips.mockResolvedValue({ data: { shops: null, products: null } })
  })

  it('정한 1건 금액으로, 다른 규칙이면 평소 1건 평균으로 싼 곳을 찾음. 실패해도 계산 결과는 그대로', async () => {
    fetchSavingTips.mockRejectedValue(new Error('x'))
    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValue(withResult(2500, 85000))
    const w = await render()
    expect(fetchSavingTips).toHaveBeenLastCalledWith(expect.objectContaining({ category: 'cafe', my_price: 2500 }))
    expect(w.get('[data-test=tips]').text()).toContain('절약 방법을 불러오지 못했어요.')
    expect(w.get('[data-test=saving]').text()).toBe('85,000원')
    expect(w.get('[data-test=open-create]').attributes('disabled')).toBeUndefined()
    vi.useFakeTimers()
    await w.get('[data-test=rule-max_count]').trigger('click')
    vi.advanceTimersByTime(400)
    expect(fetchSavingTips).toHaveBeenLastCalledWith(expect.objectContaining({ my_price: 5000 }))
  })

  it('여러 카테고리를 합치면 싼 곳 대신 하나를 고르라고 안내함', async () => {
    route.query = {}
    previewRule.mockResolvedValueOnce({ data: base({ category: null, category_label: '외식 외 1개' }) }).mockResolvedValue(withResult(2500, 85000))
    const w = await render()
    expect(w.get('[data-test=several-no-tips]').text()).toContain('카테고리를 하나 고르면')
    expect(fetchSavingTips).not.toHaveBeenCalled()
  })

  it('주소에 있는 카테고리로 기준 데이터를 받고, 첫 규칙의 가운데 값으로 서버에 계산을 요청함', async () => {
    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(withResult(2500, 85000))
    const w = await render()
    expect(previewRule.mock.calls[0][0]).toMatchObject({ category: 4 })
    expect(previewRule.mock.calls[0][0]).not.toHaveProperty('rule_type')
    expect(previewRule.mock.calls[1][0]).toMatchObject({ category: 4, rule_type: 'max_unit_price', rule_value: 2500 })
    expect(w.get('[data-test=base-cost]').text()).toBe('170,000원')
    expect(w.get('[data-test=saving]').text()).toBe('85,000원')
    expect(w.find('[data-test=comparison]').exists()).toBe(false) // 비교 통계가 없으면 칸을 숨김
    expect(w.get('[data-test=frequency]').text()).toBe('하루 2건')
  })

  it('줄인 결제의 대체 비용 계산식과 어림값 표시를 보여 줌', async () => {
    const res = withResult(2500, 93500)
    Object.assign(res.data.result, {
      rule_type: 'max_count', yearly_saving: 1640000,
      substitute: { label: '집에서 타 먹는 커피·간식', unit_cost: 500, count: 17, cost: 8500 },
    })
    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(res)
    const w = await render()
    expect(w.get('[data-test=substitute]').text()).toContain('집에서 타 먹는 커피·간식 17번 × 500원 = 8,500원')
    expect(w.get('[data-test=yearly]').text()).toBe('1년으로 치면 약 1,640,000원')
  })

  it("AI 추천의 '시뮬레이션에서 조정'으로 오면 같은 기간·규칙·목표로 시작함", async () => {
    route.query = { category: '4', rule_type: 'max_daily_amount', rule_value: '4200', start: '2026-12-01', end: '2026-12-17' }
    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(withResult(2500, 85000))
    await render()
    expect(previewRule.mock.calls[1][0]).toMatchObject({
      category: 4, start: '2026-12-01', end: '2026-12-17', rule_type: 'max_daily_amount', rule_value: 4200,
    })
  })

  it('고를 값이 하나뿐이면 움직이지 않는 슬라이더 대신 안내를 보여 줌', async () => {
    const ranges = { ...RANGES, max_unit_price: { available: false, reason: 'x' }, max_count: { available: true, min: 0, max: 0, step: 1 } }
    previewRule.mockResolvedValueOnce({ data: base({ ranges }) }).mockResolvedValueOnce(withResult(0, 0))
    const w = await render()
    expect(w.find('input[type=range]').exists()).toBe(false)
    expect(w.get('[data-test=single-value]').text()).toContain('이것 하나예요')
  })

  it('슬라이더를 움직이면 지난 결과를 흐리게 두고(만들기는 막고) 잠시 뒤 한 번만 다시 계산함', async () => {
    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(withResult(2500, 85000))
    const w = await render()
    vi.useFakeTimers()
    previewRule.mockResolvedValueOnce(withResult(3000, 102000))
    const slider = w.get('input[type=range]')
    await slider.setValue(2800)
    await slider.setValue(3000)
    expect(w.get('[data-test=sum]').classes()).toContain('outdated')
    expect(w.get('[data-test=open-create]').attributes('disabled')).toBeDefined()
    expect(previewRule).toHaveBeenCalledTimes(2)
    vi.advanceTimersByTime(300)
    await flushPromises()
    expect(previewRule).toHaveBeenCalledTimes(3)
    expect(previewRule.mock.calls[2][0]).toMatchObject({ rule_type: 'max_unit_price', rule_value: 3000 })
    expect(w.get('[data-test=saving]').text()).toBe('68,000원')
    expect(w.get('[data-test=sum]').classes()).not.toContain('outdated')
    expect(w.get('[data-test=open-create]').attributes('disabled')).toBeUndefined()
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
    expect(w.find('[data-test=rule-max_count]').exists()).toBe(false) // 고를 수 있는 것이 없으면 목표 칸을 감춤
    expect(compareRules).not.toHaveBeenCalled()
    expect(w.text()).toContain(reason)

    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(withResult(2500, 85000))
    await w.findAll('button').find((b) => b.text() === '간편 입력으로 계산하기').trigger('click')
    await flushPromises()
    expect(previewRule.mock.calls[1][0].quick).toEqual({ daily_count: '1.0', unit_price: 5000 })
  })

  it('간편 입력에서 횟수를 비우거나 0이면 아래 내용을 남기고 칸 아래에 알리며, 보내지 않음', async () => {
    previewRule.mockImplementation(async (body) => (body.rule_type ? withResult(2500, 85000) : { data: base() }))
    const w = await render()
    await w.findAll('button').find((b) => b.text() === '간편 입력').trigger('click')
    await flushPromises()
    vi.useFakeTimers()
    const calls = previewRule.mock.calls.length
    for (const wrong of ['', 0]) {
      await w.get('#quick-count').setValue(wrong)
      vi.advanceTimersByTime(400)
      await flushPromises()
      expect(w.get('[data-test=quick-count-hint]').classes()).toContain('text-danger')
      expect(w.get('[data-test=simulation]').classes()).toContain('blocked')
      expect(w.find('[data-test=saving]').exists()).toBe(true)
    }
    expect(previewRule).toHaveBeenCalledTimes(calls)
    await w.get('#quick-count').setValue(2)
    vi.advanceTimersByTime(400)
    await flushPromises()
    expect(previewRule).toHaveBeenCalledTimes(calls + 2)
    expect(w.get('[data-test=simulation]').classes()).not.toContain('blocked')
  })

  it('어떤 규칙을 골라도 챌린지 목록 제목은 같음', async () => {
    fetchChallenges.mockResolvedValue({ data: { results: [{ id: 1, title: 'a', rule_type: 'max_count', rule_value: 1, is_member: false }] } })
    previewRule.mockImplementation(async (body) => (body.rule_type ? withResult(2500, 85000) : { data: base() }))
    const w = await render()
    for (const type of ['max_unit_price', 'max_count', 'max_daily_amount']) {
      await w.get(`[data-test=rule-${type}]`).trigger('click')
      await flushPromises()
      expect(w.get('[data-test=joinable-title]').text()).toBe('함께할 수 있는 챌린지')
    }
  })

  it('고정비(통신·구독) 칩은 눌러도 계산하지 않고 안내만 보여 줌', async () => {
    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(withResult(2500, 85000))
    const w = await render()
    expect(w.findAll('.chip').map((c) => c.text())).toEqual(['전체', '외식', '카페·간식', '통신'])
    expect(w.find('[data-test=fixed-cost-note]').exists()).toBe(false)
    await w.get('[data-test=fixed-telecom]').trigger('click')
    await flushPromises()
    expect(w.get('[data-test=fixed-cost-note]').text()).toContain('요금제·계약을 바꿔야')
    expect(w.find('[data-test=fixed-setting-link]').exists()).toBe(true) // 가계부에서 바꾸기
    expect(previewRule).toHaveBeenCalledTimes(2) // 통신으로 계산 요청을 보내지 않음
    await w.findAll('.chip').find((c) => c.text() === '외식').trigger('click')
    expect(w.find('[data-test=fixed-cost-note]').exists()).toBe(false)
  })

  it('내가 고정비로 고른 카테고리만 잠금 칩이 됨 (가계부 설정)', async () => {
    auth.user = { fixed_cost_codes: ['eating_out'] }
    previewRule.mockResolvedValue({ data: base() })
    const w = await render()
    expect(w.find('[data-test=fixed-eating_out]').exists()).toBe(true)
    expect(w.find('[data-test=fixed-telecom]').exists()).toBe(false)
    expect(w.findAll('.chip:not(.chip-fixed)').map((c) => c.text())).toEqual(['전체', '카페·간식', '통신'])
  })

  it('목표 옆에 지금 수준을 보여 주고, 숫자 칸에 쓴 값은 범위·단위에 맞춰 계산함', async () => {
    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(withResult(2500, 85000))
    const w = await render()
    expect(w.get('[data-test=current-level]').text()).toBe('지금 결제 1건 평균 5,000원')
    vi.useFakeTimers()
    previewRule.mockResolvedValueOnce(withResult(4900, 10000))
    const input = w.get('[data-test=rule-input]')
    input.element.value = '7777' // 범위(최대 4,900원)를 넘는 값
    await input.trigger('change')
    vi.advanceTimersByTime(300)
    await flushPromises()
    expect(previewRule.mock.calls.at(-1)[0]).toMatchObject({ rule_type: 'max_unit_price', rule_value: 4900 })
    expect(w.get('[data-test=rule-value]').text()).toBe('4,900원')
  })

  it('횟수 목표는 문장에서 단위가 겹치지 않게 보여 줌 (1회 이하 / 매일 결제 없는 날)', async () => {
    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(withResult(2500, 85000))
    const w = await render()
    previewRule.mockResolvedValue(withResult(2500, 85000))
    await w.get('[data-test=rule-max_count]').trigger('click')
    await flushPromises()
    const sentence = () => w.get('.goal-sentence').text().replace(/\s+/g, ' ')
    expect(sentence()).toBe('매일 결제 없는 날') // 범위 0~1회의 가운데 값 = 0회
    await w.get('input[type=range]').setValue(1)
    expect(sentence()).toBe('하루 결제 1회 이하')
  })

  it('함께할 챌린지는 내 목표와 같은 규칙·가까운 값부터, 이미 참여한 것은 빼고 보여 줌', async () => {
    fetchChallenges.mockResolvedValue({ data: { results: [
      { id: 1, title: '많은 멤버', rule_type: 'max_count', rule_value: 1, is_member: false },
      { id: 2, title: '먼 값', rule_type: 'max_unit_price', rule_value: 4000, is_member: false },
      { id: 3, title: '가까운 값', rule_type: 'max_unit_price', rule_value: 2600, is_member: false },
      { id: 4, title: '참여 중', rule_type: 'max_unit_price', rule_value: 2500, is_member: true },
    ] } })
    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(withResult(2500, 85000))
    const w = await render()
    const cards = w.findAllComponents({ name: 'ChallengeCard' }).map((c) => c.props('challenge').title)
    expect(cards).toEqual(['가까운 값', '먼 값', '많은 멤버'])
    expect(w.get('[data-test=joinable-title]').text()).toBe('함께할 수 있는 챌린지')
  })

  it('카테고리를 바꾸면 앞에서 정한 목표 값을 버리고 새 범위의 가운데 값으로 계산함', async () => {
    previewRule.mockResolvedValueOnce({ data: base() }).mockResolvedValueOnce(withResult(2500, 85000))
    const w = await render()
    vi.useFakeTimers()
    previewRule.mockResolvedValueOnce(withResult(4000, 50000))
    await w.get('input[type=range]').setValue(4000)
    vi.advanceTimersByTime(300)
    await flushPromises()
    vi.useRealTimers()

    const eatingRanges = { ...RANGES, max_unit_price: { available: true, min: 1000, max: 21000, step: 1000 } }
    previewRule.mockResolvedValueOnce({ data: base({ ranges: eatingRanges }) }).mockResolvedValueOnce(withResult(11000, 85000))
    await w.findAll('.chip').find((c) => c.text() === '외식').trigger('click')
    await flushPromises()
    const last = previewRule.mock.calls.at(-1)[0]
    expect(last).toMatchObject({ categories: [1, 4], rule_type: 'max_unit_price', rule_value: 11000 }) // 4,000원이 아니라 가운데 값
  })

  describe('카테고리 전체·여러 개', () => {
    const chip = (w, name) => w.findAll('.chip').find((c) => c.text() === name)
    const active = (w) => w.findAll('.chip.active').map((c) => c.text())
    const sent = () => previewRule.mock.calls.at(-1)[0]
    const press = async (w, name) => { await chip(w, name).trigger('click'); await flushPromises() }
    const THREE = [...CATEGORIES, { id: 3, code: 'delivery', name: '배달' }]
    const label = '외식 외 2개'
    beforeEach(() => {
      route.query = {}
      fetchCategories.mockResolvedValue({ data: THREE })
      previewRule.mockImplementation(async (body) => {
        const data = { ...(body.rule_type ? withResult(2500, 85000).data : base()) }
        if (body.categories) {
          Object.assign(data, { category: null, category_label: label, ranges: { ...RANGES, max_unit_price: { available: false, reason: '가격대가 달라서' } } })
          data.baseline = { ...data.baseline, basis_label: `${label} 가계부 기준` }
        }
        return { data }
      })
    })

    it('처음에는 전체 칩만 켜지고, 고정비를 뺀 모든 카테고리를 합쳐 계산함. 챌린지 만들기는 감춤', async () => {
      const w = await render()
      expect(active(w)).toEqual(['전체'])
      expect(sent()).toMatchObject({ categories: [1, 4, 3], rule_type: 'max_count' }) // 막힌 '한 번에 쓰는 돈' 대신
      expect(sent()).not.toHaveProperty('category')
      expect(w.text()).toContain('전체 소비 진단')
      expect(w.text()).toContain('전체 가계부 기준')
      expect(w.get('[data-test=several-note]').text()).toContain('모든 카테고리')
      expect(w.find('[data-test=open-create]').exists()).toBe(false)
      expect(w.find('[data-test=joinable-title]').exists()).toBe(false)
    })

    it('카테고리를 누르면 전체가 풀리고 그 카테고리만, 이어서 누르면 더해짐', async () => {
      const w = await render()
      await press(w, '카페·간식')
      expect(active(w)).toEqual(['카페·간식'])
      expect(sent()).toMatchObject({ category: 4 })
      expect(w.find('[data-test=open-create]').exists()).toBe(true)
      await press(w, '외식')
      expect(active(w)).toEqual(['외식', '카페·간식'])
      expect(sent()).toMatchObject({ categories: [1, 4] })
      expect(w.get('[data-test=several-note]').text()).toContain('카테고리 2개')
      await press(w, '전체')
      expect(active(w)).toEqual(['전체'])
      expect(sent()).toMatchObject({ categories: [1, 4, 3] })
    })

    it('모두 빼거나 하나씩 모두 고르면 전체로 돌아감', async () => {
      const w = await render()
      await press(w, '외식')
      await press(w, '외식')
      expect(active(w)).toEqual(['전체'])
      for (const name of ['외식', '카페·간식', '배달']) await press(w, name)
      expect(active(w)).toEqual(['전체'])
    })

    it('전체에서 간편 입력으로 바꾸면 카페·간식 하나로 시작하고, 칩은 하나씩만 바뀜', async () => {
      const w = await render()
      await w.get('[data-test=mode-quick]').trigger('click')
      await flushPromises()
      expect(chip(w, '전체')).toBeUndefined()
      expect(active(w)).toEqual(['카페·간식'])
      expect(sent()).toMatchObject({ category: 4, quick: { unit_price: 5000 } })
      await press(w, '외식')
      expect(active(w)).toEqual(['외식'])
      expect(sent()).toMatchObject({ category: 1 })
    })
  })

  it('하루 1건이 안 되면 주 단위 건수로, 30일 기간이면 30일 환산을 숨김', async () => {
    const quiet = base({ days: 30, baseline: { ...base().baseline, daily_count: 0.77, weekly_count: 5.4 } })
    previewRule.mockResolvedValueOnce({ data: quiet }).mockResolvedValueOnce({ data: { ...withResult(2500, 85000).data, days: 30 } })
    const w = await render()
    expect(w.get('[data-test=frequency]').text()).toBe('주 5.4건')
    expect(w.find('[data-test=monthly]').exists()).toBe(false)
  })

  describe('절약 방법 비교·대체 비용·결과', () => {
    const way = (type, value, saving) => ({ ...withResult(value, 170000 - saving).data.result, rule_type: type, rule_value: value })
    const last = () => previewRule.mock.calls.at(-1)[0]
    beforeEach(() => {
      previewRule.mockImplementation(async (body) => (body.rule_type ? withResult(body.rule_value, 85000) : { data: base() }))
      compareRules.mockResolvedValue({ data: { days: 17, candidates: [way('max_unit_price', 3500, 51000), way('max_count', 1, 76500)] } })
    })

    it('방법 카드를 누르면 그 규칙과 목표로 계산하고 카드가 켜짐', async () => {
      const w = await render()
      expect(compareRules.mock.calls[0][0]).toEqual({ category: 4, start: expect.any(String), end: expect.any(String) })
      const cards = w.findAll('[data-test=way]')
      expect(cards.map((c) => c.text())).toEqual([expect.stringContaining('결제 1건 3,500원 이하'), expect.stringContaining('하루 결제 1회 이하')])
      await cards[1].trigger('click')
      await flushPromises()
      expect(last()).toMatchObject({ rule_type: 'max_count', rule_value: 1 })
      expect(w.findAll('[data-test=way]')[1].attributes('aria-pressed')).toBe('true')
      expect(w.get('[data-test=rule-value]').text()).toBe('1회')
      expect(w.text()).not.toContain('AI 추천이에요')
    })

    it('비교에 실패해도 계산 결과는 그대로 보이고 다시 불러올 수 있음', async () => {
      compareRules.mockRejectedValueOnce(new Error('x'))
      const w = await render()
      expect(w.get('[data-test=saving]').text()).toBe('85,000원')
      await w.findAll('button').find((b) => b.text() === '다시 불러오기').trigger('click')
      await flushPromises()
      expect(w.findAll('[data-test=way]')).toHaveLength(2)
    })

    it('대체 비용은 횟수·하루 규칙에서만 고르고, 바꾸면 결과와 비교를 함께 다시 계산함', async () => {
      const w = await render()
      expect(w.find('[data-test=sub-options]').exists()).toBe(false) // 한 번에 쓰는 돈
      await w.get('[data-test=rule-max_count]').trigger('click')
      await flushPromises()
      expect(last()).not.toHaveProperty('substitute_options') // 기본값은 보내지 않음
      expect(w.get('[data-test=sub-options]').text()).toContain('서비스가 정한 추정값')
      await w.get('[data-test=sub-none]').trigger('change')
      await flushPromises()
      expect(last().substitute_options).toEqual({ mode: 'none' })
      expect(compareRules.mock.calls.at(-1)[0].substitute_options).toEqual({ mode: 'none' })
      // 규칙을 한 번에 쓰는 돈으로 바꾸면 남은 설정을 보내지 않음
      await w.get('[data-test=rule-max_unit_price]').trigger('click')
      await flushPromises()
      expect(last()).not.toHaveProperty('substitute_options')
    })

    it('직접 정한 대체 비용이 비었으면 보내지 않고 만들기를 막음', async () => {
      const w = await render()
      await w.get('[data-test=rule-max_count]').trigger('click')
      await w.get('[data-test=sub-custom]').trigger('change')
      await flushPromises()
      expect(last().substitute_options).toEqual({ mode: 'custom', unit_cost: 500 })
      vi.useFakeTimers()
      const calls = previewRule.mock.calls.length
      await w.get('[data-test=sub-cost]').setValue('')
      vi.advanceTimersByTime(400)
      await flushPromises()
      expect(previewRule).toHaveBeenCalledTimes(calls)
      expect(w.get('[data-test=sub-cost-hint]').classes()).toContain('text-danger')
      expect(w.get('[data-test=open-create]').attributes('disabled')).toBeDefined()
      await w.get('[data-test=sub-cost]').setValue(1500)
      vi.advanceTimersByTime(400)
      await flushPromises()
      expect(last().substitute_options).toEqual({ mode: 'custom', unit_cost: 1500 })
      expect(w.get('[data-test=open-create]').attributes('disabled')).toBeUndefined()
    })

    it('여러 카테고리면 직접 입력을 숨기고, 카테고리를 바꾸면 대체 비용이 기본값으로 돌아감', async () => {
      const w = await render()
      await w.get('[data-test=rule-max_count]').trigger('click')
      await w.get('[data-test=sub-custom]').trigger('change')
      await flushPromises()
      await w.findAll('.chip').find((c) => c.text() === '외식').trigger('click')
      await flushPromises()
      expect(last()).toMatchObject({ categories: [1, 4] })
      expect(last()).not.toHaveProperty('substitute_options')
      expect(w.find('[data-test=sub-custom]').exists()).toBe(false)
      expect(w.find('[data-test=sub-none]').exists()).toBe(true)
    })

    it('유지·대체·절약을 막대와 금액으로 나누고, 지출이 늘면 막대 대신 알리며 만들기를 막음', async () => {
      const answer = (extra) => async (body) => {
        const res = body.rule_type ? withResult(1, 93500) : { data: base() }
        if (body.rule_type) Object.assign(res.data.result, extra)
        return res
      }
      const substitute = { label: '집 커피', unit_cost: 500, count: 17, cost: 8500, count_basis: 'reduced_transactions', capped: false }
      previewRule.mockImplementation(answer({ spent_cost: 85000, gross_saving: 85000, saving: 76500, substitute }))
      let w = await render()
      expect(['spent', 'sub', 'save'].map((k) => w.get(`[data-test=part-${k}]`).text())).toEqual(['85,000원', '8,500원', '76,500원'])
      expect(w.get('[data-test=stack]').attributes('aria-label')).toContain('대신 쓰는 돈 8,500원')
      expect(w.get('[data-test=how]').text()).toContain('85,000원 − 8,500원 = 76,500원')

      previewRule.mockImplementation(answer({ spent_cost: 85000, gross_saving: 85000, expected_cost: 187000, saving: -17000,
        saving_rate: -0.1, substitute: { ...substitute, unit_cost: 6000, cost: 102000 } }))
      w = await render()
      expect(w.find('[data-test=stack]').exists()).toBe(false)
      expect(w.get('[data-test=no-saving]').text()).toContain('오히려 늘어요')
      expect(w.get('[data-test=sum]').text()).toContain('늘어나는 지출')
      expect(w.get('[data-test=open-create]').attributes('disabled')).toBeDefined()
    })

    it('기다리는 사이 목표를 바꾸면 늦게 온 앞 결과를 최신으로 치지 않음', async () => {
      const w = await render()
      let answer
      previewRule.mockImplementationOnce(() => new Promise((resolve) => { answer = resolve }))
      await w.get('[data-test=rule-max_daily_amount]').trigger('click')
      vi.useFakeTimers()
      await w.get('input[type=range]').setValue(3000) // 0.3초가 지나기 전에 앞 결과가 도착
      answer(withResult(4500, 100))
      await flushPromises()
      expect(w.get('[data-test=saving]').text()).toBe('85,000원')
      expect(w.get('[data-test=open-create]').attributes('disabled')).toBeDefined()
      vi.advanceTimersByTime(300)
      await flushPromises()
      expect(last()).toMatchObject({ rule_type: 'max_daily_amount', rule_value: 3000 })
      expect(w.get('[data-test=open-create]').attributes('disabled')).toBeUndefined()
    })

    it('기록이 적으면 알리고 간편 입력으로 바꿀 수 있음', async () => {
      const low = base({ data_quality: { level: 'low', warnings: ['결제 기록이 2건뿐이라 평소 소비와 다를 수 있어요.'] } })
      previewRule.mockImplementation(async (body) => (body.rule_type ? withResult(2500, 85000) : { data: low }))
      const w = await render()
      expect(w.get('[data-test=quality]').text()).toBe('기록 부족')
      await w.get('[data-test=quality-quick]').trigger('click')
      await flushPromises()
      expect(last()).toHaveProperty('quick')
    })

    it('날짜별 막대는 쓴 날만 그리고, 가구 평균과의 차이를 비율로 보여 줌', async () => {
      const day = (n, amount, count) => ({ start: `2026-12-0${n}`, end: `2026-12-0${n}`, amount, count })
      previewRule.mockImplementation(async (body) => (body.rule_type ? withResult(2500, 85000) : { data: base({
        chart: { unit: 'day', points: [day(1, 5000, 1), day(2, 0, 0), day(3, 9000, 2)] },
        comparison: { available: true, label: '음식·숙박', source: '가계동향조사', year: 2025, household_size: 3,
          my_monthly: 200000, average: 160000, diff: 40000, diff_rate: 0.25 },
      }) }))
      const w = await render()
      expect(w.findAll('[data-test=bar]')).toHaveLength(2)
      expect(w.get('[data-test=spending-chart]').attributes('aria-label')).toContain('12/3 9,000원')
      expect(w.get('[data-test=comparison-diff]').text()).toBe('평균보다 40,000원 (25%) 많아요')
      expect(w.get('[data-test=comparison]').text()).toContain('3인 이상 가구도')
    })

    it('계산에 실패하면 다시 계산할 수 있음', async () => {
      let fail = true
      previewRule.mockImplementation(async (body) => {
        if (!body.rule_type) return { data: base() }
        if (fail) throw new Error('x')
        return withResult(2500, 85000)
      })
      const w = await render()
      expect(w.get('[data-test=open-create]').attributes('disabled')).toBeDefined()
      fail = false
      await w.get('[data-test=retry-result]').trigger('click')
      await flushPromises()
      expect(w.get('[data-test=saving]').text()).toBe('85,000원')
    })
  })
})
