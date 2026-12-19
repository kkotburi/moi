import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

vi.mock('@/api/ledger', () => ({
  fetchCategories: vi.fn(), fetchExpenses: vi.fn(), fetchSummary: vi.fn(),
  createExpense: vi.fn(), updateExpense: vi.fn(), deleteExpense: vi.fn(),
}))

const api = await import('@/api/ledger')
const { default: LedgerView } = await import('@/views/LedgerView.vue')

const SUMMARY = { data: { days: 19, total: 0, planned_amount: 0, impulse_amount: 0, by_category: [] } }
const expense = (id) => ({ id, category: 1, category_name: '외식', category_color: '#000', title: `기록 ${id}`, amount: 1000, spent_on: '2026-12-01', is_planned: true, memo: '' })
const page = (results, extra = {}) => ({ data: { results, next: null, previous: null, ...extra } })
const button = (w, label) => w.findAll('button').find((b) => b.text() === label)

async function render() {
  const w = mount(LedgerView, { global: { stubs: { RouterLink: true, CategoryBars: true } } })
  await flushPromises()
  return w
}

describe('가계부', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.fetchCategories.mockResolvedValue({ data: [{ id: 1, name: '외식' }] })
    api.fetchSummary.mockResolvedValue(SUMMARY)
    vi.spyOn(window, 'confirm').mockReturnValue(true)
    vi.spyOn(window, 'alert').mockImplementation(() => {})
  })

  it('둘째 쪽의 마지막 기록을 지우면 첫 쪽을 불러옴', async () => {
    api.fetchExpenses
      .mockResolvedValueOnce(page([expense(1)], { next: '?page=2' }))
      .mockResolvedValueOnce(page([expense(2)], { previous: '?page=1' }))
      .mockResolvedValue(page([expense(1)], { next: null }))
    api.deleteExpense.mockResolvedValueOnce({})
    const w = await render()
    await button(w, '다음').trigger('click')
    await flushPromises()
    expect(api.fetchExpenses).toHaveBeenLastCalledWith(expect.objectContaining({ page: 2 }))

    await button(w, '삭제').trigger('click')
    await flushPromises()
    expect(api.deleteExpense).toHaveBeenCalledWith(2)
    expect(api.fetchExpenses).toHaveBeenLastCalledWith(expect.objectContaining({ page: 1 }))
  })

  it('카테고리를 바꾸면 첫 쪽부터, 늦게 온 옛 응답은 버림', async () => {
    let slow
    api.fetchExpenses
      .mockResolvedValueOnce(page([expense(1)], { next: '?page=2' }))
      .mockReturnValueOnce(new Promise((r) => { slow = r })) // 둘째 쪽 (늦게 옴)
      .mockResolvedValueOnce(page([expense(3)]))
    const w = await render()
    await button(w, '다음').trigger('click')
    await w.findAll('select')[1].setValue(1) // 목록 위 카테고리 필터
    await flushPromises()
    expect(api.fetchExpenses).toHaveBeenLastCalledWith(expect.objectContaining({ page: 1, category: 1 }))
    slow(page([expense(2)]))
    await flushPromises()
    expect(w.text()).toContain('기록 3')
    expect(w.text()).not.toContain('기록 2')
  })

  it('저장에 실패하면 입력을 남기고, 저장 중에는 다시 보내지 않음', async () => {
    api.fetchExpenses.mockResolvedValue(page([]))
    let fail
    api.createExpense.mockReturnValueOnce(new Promise((_, reject) => { fail = reject }))
    const w = await render()
    const form = w.find('form')
    await form.find('select').setValue(1)
    await form.find('input[maxlength="50"]').setValue('점심')
    await form.find('input[type="number"]').setValue(9000)
    await form.trigger('submit')
    await form.trigger('submit')
    expect(api.createExpense).toHaveBeenCalledTimes(1)
    fail({ response: { data: { amount: ['금액을 확인해 주세요.'] } } })
    await flushPromises()
    expect(window.alert).toHaveBeenCalledWith('금액을 확인해 주세요.')
    expect(form.find('input[maxlength="50"]').element.value).toBe('점심')
  })

  it('같은 날짜끼리 묶어 날짜마다 합계를 보여 줌', async () => {
    const a = expense(1), b = { ...expense(2), amount: 2500 }, c = { ...expense(3), spent_on: '2026-11-30' }
    api.fetchExpenses.mockResolvedValue(page([a, b, c]))
    const w = await render()
    const heads = w.findAll('[data-test=day-head]').map((h) => h.findAll('span').map((x) => x.text()).join(' '))
    expect(heads).toEqual(['2026-12-01 3,500원', '2026-11-30 1,000원'])
  })

  it('충동 소비 버튼으로 고르고, 새 기록을 추가하면 분석 보기 안내가 나옴', async () => {
    api.fetchExpenses.mockResolvedValue(page([]))
    api.createExpense.mockResolvedValueOnce({ data: {} })
    const w = await render()
    const form = w.find('form')
    await form.find('select').setValue(1)
    await form.find('input[maxlength="50"]').setValue('야식')
    await form.find('input[type="number"]').setValue(12000)
    await w.get('[data-test=impulse]').trigger('click')
    await form.trigger('submit')
    await flushPromises()
    expect(api.createExpense.mock.calls[0][0].is_planned).toBe(false)
    expect(w.find('[data-test=added]').exists()).toBe(true)
  })
})
