import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

vi.mock('@/api/ledger', () => ({ fetchSummary: vi.fn() }))
vi.mock('@/api/simulations', () => ({
  previewSimulation: vi.fn(), saveSimulation: vi.fn(), fetchSimulations: vi.fn(), deleteSimulation: vi.fn(),
}))

const { fetchSummary } = await import('@/api/ledger')
const { previewSimulation, saveSimulation, fetchSimulations } = await import('@/api/simulations')
const { default: SimulationView } = await import('@/views/SimulationView.vue')

const SUMMARY = { by_category: [{ category: 1, name: '외식', amount: 100000 }] }
const page = (results, extra = {}) => ({ data: { results, next: null, previous: null, count: results.length, ...extra } })
const previewOf = (target) => ({
  data: {
    start: '2026-11-20', end: '2026-12-19', days: 30, past_total: 100000,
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
  const w = mount(SimulationView, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
  await flushPromises()
  return w
}

const targetInput = (w) => w.findAll('tbody input')[1]
const calcButton = (w) => w.findAll('button').find((b) => b.text().includes('계산'))

describe('절약 시뮬레이션', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchSummary.mockResolvedValue({ data: SUMMARY })
    fetchSimulations.mockResolvedValue(page([]))
  })

  it('계산한 뒤 목표 금액을 바꾸면 결과를 지우고 저장할 수 없음', async () => {
    previewSimulation.mockResolvedValueOnce(previewOf(80000))
    const w = await render()
    await targetInput(w).setValue(80000)
    await calcButton(w).trigger('click')
    await flushPromises()
    expect(w.text()).toContain('20,000원 절약')
    expect(w.find('form').exists()).toBe(true)

    await targetInput(w).setValue(70000)
    expect(w.text()).not.toContain('20,000원 절약')
    expect(w.find('form').exists()).toBe(false) // 저장 양식은 결과가 있을 때만
  })

  it('저장할 때는 화면에 보이는 결과를 계산한 요청을 그대로 보냄', async () => {
    previewSimulation.mockResolvedValueOnce(previewOf(80000))
    saveSimulation.mockResolvedValueOnce({ data: {} })
    const w = await render()
    await targetInput(w).setValue(80000)
    await calcButton(w).trigger('click')
    await flushPromises()
    await w.find('form input').setValue('외식 줄이기')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(saveSimulation).toHaveBeenCalledWith({
      ...previewSimulation.mock.calls[0][0], title: '외식 줄이기',
    })
    expect(saveSimulation.mock.calls[0][0].items).toEqual([{ category: 1, target_amount: 80000 }])
  })

  it('계산이 실패하면 이전 결과가 남지 않음', async () => {
    previewSimulation.mockResolvedValueOnce(previewOf(80000))
    previewSimulation.mockRejectedValueOnce({ response: { data: { detail: '계산 오류' } } })
    const w = await render()
    await targetInput(w).setValue(80000)
    await calcButton(w).trigger('click')
    await flushPromises()
    await calcButton(w).trigger('click')
    await flushPromises()
    expect(w.text()).toContain('계산 오류')
    expect(w.text()).not.toContain('결과 (') // 결과 카드 제목
  })

  it('계산 중에 입력을 바꾸면 늦게 온 옛 결과는 버림', async () => {
    const slow = deferred()
    previewSimulation.mockReturnValueOnce(slow.promise)
    const w = await render()
    await targetInput(w).setValue(80000)
    await calcButton(w).trigger('click')
    await targetInput(w).setValue(50000)
    slow.resolve(previewOf(80000))
    await flushPromises()
    expect(w.text()).not.toContain('결과 (') // 결과 카드 제목
  })

  it('계산 중에는 다시 누를 수 없음', async () => {
    const slow = deferred()
    previewSimulation.mockReturnValueOnce(slow.promise)
    const w = await render()
    await targetInput(w).setValue(80000)
    await calcButton(w).trigger('click')
    expect(calcButton(w).attributes('disabled')).toBeDefined()
    await calcButton(w).trigger('click')
    expect(previewSimulation).toHaveBeenCalledTimes(1)
    slow.resolve(previewOf(80000))
    await flushPromises()
  })

  it('목표가 지난 금액보다 크면 증가로 표시', async () => {
    previewSimulation.mockResolvedValueOnce(previewOf(110000))
    const w = await render()
    await targetInput(w).setValue(110000)
    await calcButton(w).trigger('click')
    await flushPromises()
    expect(w.text()).toContain('10,000원 증가')
    expect(w.text()).not.toContain('10,000원 절약')
    expect(w.find('.text-negative').exists()).toBe(true)
  })

  it('저장 목록은 서버 총액을 쓰고 다음 쪽을 불러옴', async () => {
    const sim = { id: 1, title: '전체 목표', start_on: '2026-11-01', end_on: '2026-11-30', created_at: '2026-12-01T00:00:00Z', period_saving: 50000,
      items: [{ id: 1, category_name: '전체', past_amount: 300000, target_amount: 250000, saving: 50000 }, { id: 2, category_name: '외식', past_amount: 100000, target_amount: 40000, saving: 60000 }] }
    fetchSimulations.mockResolvedValueOnce(page([sim], { next: '/api/v1/simulations/?page=2', count: 21 }))
    fetchSimulations.mockResolvedValueOnce(page([], { previous: '/api/v1/simulations/', count: 21 }))
    const w = await render()
    expect(w.text()).toContain('50,000원 절약') // 110,000원(항목 합)이 아니라 서버 값
    await w.findAll('button').find((b) => b.text() === '다음').trigger('click')
    await flushPromises()
    expect(fetchSimulations).toHaveBeenLastCalledWith({ page: 2 })
  })
})
