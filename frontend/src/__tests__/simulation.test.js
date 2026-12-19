import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

vi.mock('@/api/ledger', () => ({ fetchSummary: vi.fn() }))
vi.mock('@/api/simulations', () => ({
  previewSimulation: vi.fn(), saveSimulation: vi.fn(), fetchSimulations: vi.fn(), deleteSimulation: vi.fn(),
}))

const { fetchSummary } = await import('@/api/ledger')
const { previewSimulation, saveSimulation, fetchSimulations, deleteSimulation } = await import('@/api/simulations')
const { default: SimulationView } = await import('@/views/SimulationView.vue')

const SUMMARY = { by_category: [
  { category: 1, code: 'eating_out', name: '외식', amount: 100000 },
  { category: 6, code: 'telecom', name: '통신', amount: 55000 },
] }
const page = (results, extra = {}) => ({ data: { results, next: null, previous: null, count: results.length, ...extra } })
const previewOf = (target, days = 30) => ({
  data: {
    start: '2026-11-20', end: '2026-12-19', days, past_total: 100000,
    items: [{ category: 1, category_name: '외식', past_amount: 100000, target_amount: target, saving: 100000 - target, saving_rate: (100000 - target) / 100000 }],
    period_saving: 100000 - target, monthly_saving: 100000 - target, yearly_saving: (100000 - target) * 12,
  },
})

// 응답을 원하는 때에 돌려주는 요청 (순서 역전 확인용)
function deferred() {
  let resolve
  const promise = new Promise((r) => { resolve = r })
  return { promise, resolve }
}

async function render() {
  const w = mount(SimulationView, { global: { stubs: { RouterLink: { props: ['to'], template: '<a><slot /></a>' } } } })
  await flushPromises()
  return w
}

const rateInput = (w) => w.findAll('[data-test=sim-row] input')[0] // 외식
// 비율을 넣고 자동 계산 대기 시간이 지나게 함
async function typeRate(w, value) {
  await rateInput(w).setValue(value)
  vi.advanceTimersByTime(400)
  await flushPromises()
}

describe('절약 시뮬레이션', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.useFakeTimers()
    fetchSummary.mockResolvedValue({ data: SUMMARY })
    fetchSimulations.mockResolvedValue(page([]))
  })
  afterEach(() => vi.useRealTimers())

  it('줄일 비율을 넣으면 잠시 뒤 자동으로 계산하고, 바꾸면 결과를 지움', async () => {
    previewSimulation.mockResolvedValueOnce(previewOf(80000))
    const w = await render()
    expect(w.find('[data-test=hint]').exists()).toBe(true)
    await typeRate(w, 20)
    expect(previewSimulation.mock.calls[0][0].items).toEqual([{ category: 1, target_amount: 80000 }])
    expect(w.text()).toContain('20,000원 절약')
    expect(w.find('form').exists()).toBe(true)

    await rateInput(w).setValue(30)
    expect(w.text()).not.toContain('20,000원 절약')
    expect(w.find('form').exists()).toBe(false) // 저장 양식은 결과가 있을 때만
  })

  it('비율은 0~100으로 잘라서 목표가 실제보다 커지거나 음수가 되지 않음', async () => {
    previewSimulation.mockResolvedValue(previewOf(0))
    const w = await render()
    await typeRate(w, 150)
    expect(previewSimulation.mock.calls[0][0].items).toEqual([{ category: 1, target_amount: 0 }])
    previewSimulation.mockClear()
    await typeRate(w, -30)
    expect(previewSimulation).not.toHaveBeenCalled() // 0%면 줄일 게 없어 계산하지 않음
  })

  it('고정비는 접힌 묶음으로 따로 보여 줌', async () => {
    const w = await render()
    const fixed = w.get('[data-test=fixed-rows]')
    expect(fixed.text()).toContain('통신')
    expect(fixed.attributes('open')).toBeUndefined()
  })

  it('저장할 때는 화면에 보이는 결과를 계산한 요청을 그대로 보내고, 제목이 없으면 저장 버튼을 막음', async () => {
    previewSimulation.mockResolvedValueOnce(previewOf(80000))
    saveSimulation.mockResolvedValueOnce({ data: {} })
    const w = await render()
    await typeRate(w, 20)
    expect(w.get('form button').attributes('disabled')).toBeDefined()
    await w.find('form input').setValue('외식 줄이기')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(saveSimulation).toHaveBeenCalledWith({ ...previewSimulation.mock.calls[0][0], title: '외식 줄이기' })
  })

  it('계산이 실패하면 이전 결과가 남지 않음', async () => {
    previewSimulation.mockResolvedValueOnce(previewOf(80000))
    previewSimulation.mockRejectedValueOnce({ response: { data: { detail: '계산 오류' } } })
    const w = await render()
    await typeRate(w, 20)
    await typeRate(w, 30)
    expect(w.text()).toContain('계산 오류')
    expect(w.text()).not.toContain('결과 (') // 결과 카드 제목
  })

  it('계산 중에 입력을 바꾸면 늦게 온 옛 결과는 버림', async () => {
    const slow = deferred()
    previewSimulation.mockReturnValueOnce(slow.promise)
    const w = await render()
    await typeRate(w, 20)
    await rateInput(w).setValue(50)
    slow.resolve(previewOf(80000))
    await flushPromises()
    expect(w.text()).not.toContain('결과 (')
  })

  it('30일 기간이면 30일 환산을 숨기고, 결과 줄에서 챌린지로 이어짐', async () => {
    previewSimulation.mockResolvedValueOnce(previewOf(80000, 30))
    const w = await render()
    await typeRate(w, 20)
    expect(w.find('[data-test=monthly]').exists()).toBe(false)
    expect(w.find('[data-test=to-challenge]').exists()).toBe(true)
  })

  it('저장 목록은 서버 총액을 쓰고, 상세는 펼쳐야 보이며, 삭제는 한 번 더 확인함', async () => {
    const sim = { id: 1, title: '전체 목표', start_on: '2026-11-01', end_on: '2026-11-30', created_at: '2026-12-01T00:00:00Z', period_saving: 50000,
      items: [{ id: 1, category_name: '전체', past_amount: 300000, target_amount: 250000, saving: 50000 }, { id: 2, category_name: '외식', past_amount: 100000, target_amount: 40000, saving: 60000 }] }
    fetchSimulations.mockResolvedValueOnce(page([sim], { next: '/api/v1/simulations/?page=2', count: 21 }))
    const w = await render()
    expect(w.text()).toContain('50,000원 절약') // 110,000원(항목 합)이 아니라 서버 값
    expect(w.find('[data-test=saved-detail]').exists()).toBe(false)
    await w.findAll('button').find((b) => b.text().includes('전체 목표')).trigger('click')
    expect(w.get('[data-test=saved-detail]').text()).toContain('외식')

    await w.findAll('button').find((b) => b.text() === '삭제').trigger('click')
    expect(deleteSimulation).not.toHaveBeenCalled()
    deleteSimulation.mockResolvedValueOnce({})
    await w.findAll('button').find((b) => b.text() === '정말 삭제').trigger('click')
    await flushPromises()
    expect(deleteSimulation).toHaveBeenCalledWith(1)
  })

  it('저장 목록 다음 쪽을 불러옴', async () => {
    fetchSimulations.mockResolvedValueOnce(page([], { next: '/api/v1/simulations/?page=2', count: 21 }))
    fetchSimulations.mockResolvedValueOnce(page([], { previous: '/api/v1/simulations/', count: 21 }))
    const w = await render()
    await w.findAll('button').find((b) => b.text() === '다음').trigger('click')
    await flushPromises()
    expect(fetchSimulations).toHaveBeenLastCalledWith({ page: 2 })
  })
})
