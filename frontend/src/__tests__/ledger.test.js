import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/utils/dialog', () => ({ askConfirm: vi.fn(), showAlert: vi.fn() }))
vi.mock('@/api/ledger', () => ({
  fetchCategories: vi.fn(), fetchExpenses: vi.fn(), fetchSummary: vi.fn(),
  createExpense: vi.fn(), updateExpense: vi.fn(), deleteExpense: vi.fn(),
}))

const dialog = await import('@/utils/dialog')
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
    setActivePinia(createPinia()) // 로그인 사용자 없음 = 고정비 기본값(통신·구독)
    vi.clearAllMocks()
    api.fetchCategories.mockResolvedValue({ data: [{ id: 1, name: '외식' }] })
    api.fetchSummary.mockResolvedValue(SUMMARY)
    dialog.askConfirm.mockResolvedValue(true)
  })

  it('목록 끝이 보이면 다음 쪽을 이어 붙이고, 지운 뒤에는 보던 만큼 다시 불러옴', async () => {
    let show
    const observe = vi.fn()
    vi.stubGlobal('IntersectionObserver', class { constructor(cb) { show = () => cb([{ isIntersecting: true }]) } observe = observe; disconnect() {} })
    const many = (from, n) => Array.from({ length: n }, (_, i) => expense(from + i))
    api.fetchExpenses
      .mockResolvedValueOnce(page(many(1, 20), { count: 41, next: '?page=2' }))
      .mockResolvedValueOnce(page(many(20, 20), { count: 41, next: '?page=3' })) // 20번은 이미 있음
      .mockResolvedValue(page(many(2, 40), { count: 40 }))
    api.deleteExpense.mockResolvedValueOnce({})
    const w = await render()
    expect(observe).toHaveBeenCalled()
    expect(w.get('[data-test=shown]').text()).toBe('전체 41건 중 20건')
    show()
    show() // 불러오는 중에는 또 부르지 않음
    await flushPromises()
    expect(api.fetchExpenses).toHaveBeenCalledTimes(2)
    expect(api.fetchExpenses).toHaveBeenLastCalledWith(expect.objectContaining({ page: 2 }))
    expect(w.findAll('button').filter((b) => b.text() === '수정')).toHaveLength(39)

    await button(w, '삭제').trigger('click')
    await flushPromises()
    expect(api.fetchExpenses).toHaveBeenLastCalledWith(expect.objectContaining({ page_size: 40 }))
    expect(w.get('[data-test=shown]').text()).toBe('전체 40건')
    expect(w.find('[data-test=more]').exists()).toBe(false)
    vi.unstubAllGlobals()
  })

  it('더 불러오지 못하면 보던 목록은 두고 다시 시도할 수 있음', async () => {
    api.fetchExpenses
      .mockResolvedValueOnce(page([expense(1)], { count: 21, next: '?page=2' }))
      .mockRejectedValueOnce(new Error('network'))
      .mockResolvedValueOnce(page([expense(2)], { count: 21 }))
    const w = await render()
    // 마지막 날짜는 덜 불러왔을 수 있어 합계를 아직 보여 주지 않음
    expect(w.get('[data-test=day-head]').text()).toBe('2026-12-01')
    await button(w, '더 보기').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('기록 1')
    await button(w, '다시 시도').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('기록 2')
    expect(w.get('[data-test=day-head]').text()).toContain('2,000원')
  })

  it('카테고리를 바꾸면 처음부터, 늦게 온 옛 응답은 버림', async () => {
    let slow
    api.fetchExpenses
      .mockResolvedValueOnce(page([expense(1)], { next: '?page=2' }))
      .mockReturnValueOnce(new Promise((r) => { slow = r })) // 둘째 쪽 (늦게 옴)
      .mockResolvedValueOnce(page([expense(3)]))
    const w = await render()
    await button(w, '더 보기').trigger('click')
    await w.findAll('select')[1].setValue(1) // 목록 위 카테고리 필터
    await flushPromises()
    expect(api.fetchExpenses).toHaveBeenLastCalledWith(expect.objectContaining({ category: 1 }))
    expect(api.fetchExpenses.mock.lastCall[0].page).toBeUndefined()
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
    await form.find('[data-test=amount]').setValue(9000)
    await form.trigger('submit')
    await form.trigger('submit')
    expect(api.createExpense).toHaveBeenCalledTimes(1)
    fail({ response: { data: { amount: ['금액을 확인해 주세요.'] } } })
    await flushPromises()
    expect(w.get('[data-test=form-alert]').text()).toBe('금액을 확인해 주세요.')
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
    await form.find('[data-test=amount]').setValue(12000)
    await w.get('[data-test=impulse]').trigger('click')
    await form.trigger('submit')
    await flushPromises()
    expect(api.createExpense.mock.calls[0][0].is_planned).toBe(false)
    expect(w.find('[data-test=added]').exists()).toBe(true)
  })

  it('카테고리로 거르면 그 카테고리의 기간 합계를 보여 줌', async () => {
    api.fetchSummary.mockResolvedValue({ data: { ...SUMMARY.data, total: 40000, by_category: [
      { category: 1, code: 'eating_out', name: '외식', amount: 10000, count: 4, ratio: 0.25 }] } })
    api.fetchExpenses.mockResolvedValue(page([]))
    const w = await render()
    expect(w.find('[data-test=picked-total]').exists()).toBe(false)
    await w.findAll('select')[1].setValue(1)
    await flushPromises()
    expect(w.get('[data-test=picked-total]').text()).toBe('외식 10,000원 · 4건 · 전체 지출의 25%')
  })

  it('고정비 합계와 배지를 보여 주고, 고정비 카테고리를 골라 저장함', async () => {
    const { useAuthStore } = await import('@/stores/auth')
    const auth = useAuthStore()
    auth.user = { fixed_cost_codes: ['telecom'] }
    const save = vi.spyOn(auth, 'updateProfile').mockImplementation(async (body) => { auth.user = { ...auth.user, ...body } })
    api.fetchCategories.mockResolvedValue({ data: [{ id: 1, code: 'eating_out', name: '외식' }, { id: 6, code: 'telecom', name: '통신' }] })
    api.fetchSummary.mockResolvedValue({ data: { ...SUMMARY.data, total: 80000, by_category: [
      { category: 6, code: 'telecom', name: '통신', amount: 55000 }, { category: 1, code: 'eating_out', name: '외식', amount: 25000 }] } })
    api.fetchExpenses.mockResolvedValue(page([{ ...expense(1), category: 6, category_name: '통신' }, expense(2)]))
    const w = await render()
    expect(w.get('[data-test=fixed-total]').text()).toBe('고정비 55,000원 · 그 외 25,000원')
    expect(w.findAll('[data-test=fixed-badge]')).toHaveLength(1)
    expect(w.get('[data-test=fixed-box]').text()).toContain('통신')
    await w.get('[data-test=fixed-edit]').trigger('click')
    await w.get('[data-test=fixed-eating_out]').trigger('click')
    await w.get('[data-test=fixed-telecom]').trigger('click')
    await w.get('[data-test=fixed-save]').trigger('click')
    await flushPromises()
    expect(save).toHaveBeenCalledWith({ fixed_cost_codes: ['eating_out'] })
    expect(w.get('[data-test=fixed-total]').text()).toBe('고정비 25,000원 · 그 외 55,000원')
    await w.get('[data-test=fixed-edit]').trigger('click')
    await w.get('[data-test=fixed-reset]').trigger('click')
    expect(save).toHaveBeenLastCalledWith({ fixed_cost_codes: null })
  })

  it('미래 날짜는 예정 지출로 저장하고, 보기를 누르면 그 기간을 보여 줌', async () => {
    const { addDays, today } = await import('@/utils/format')
    const later = addDays(today(), 5)
    api.fetchExpenses.mockResolvedValue(page([{ ...expense(1), spent_on: later }]))
    api.fetchSummary.mockResolvedValue({ data: { ...SUMMARY.data, upcoming: { count: 1, amount: 1000, last_date: later } } })
    api.createExpense.mockResolvedValueOnce({ data: {} })
    const w = await render()
    const form = w.find('form')
    await form.find('select').setValue(1)
    await form.find('input[maxlength="50"]').setValue('여행')
    await form.find('[data-test=amount]').setValue(1000)
    await w.get('[data-test=spent-on]').setValue(later)
    expect(w.find('[data-test=upcoming-hint]').exists()).toBe(true)
    await form.trigger('submit')
    await flushPromises()
    expect(api.createExpense.mock.calls[0][0].spent_on).toBe(later)
    expect(w.find('[data-test=added-upcoming]').exists()).toBe(true)
    expect(w.get('[data-test=upcoming]').text()).toContain('1건 · 1,000원')
    await w.get('[data-test=show-upcoming]').trigger('click')
    await flushPromises()
    expect(api.fetchExpenses).toHaveBeenLastCalledWith({ start: addDays(today(), 1), end: later })
    expect(w.find('[data-test=upcoming-badge]').exists()).toBe(true)
  })

  it('날짜·카테고리·내용·금액 순서로 묻고, 금액은 쉼표로 보여 주되 숫자로 저장함', async () => {
    api.fetchExpenses.mockResolvedValue(page([]))
    api.createExpense.mockResolvedValueOnce({ data: {} })
    const w = await render()
    const form = w.find('form')
    expect(form.findAll('[required]').map((el) => el.attributes('data-label'))).toEqual(['날짜', '카테고리', '내용', '금액'])
    await form.find('select').setValue(1)
    await form.find('input[maxlength="50"]').setValue('노트북')
    const amount = form.find('[data-test=amount]')
    await amount.setValue('1234567원')
    expect(amount.element.value).toBe('1,234,567')
    await form.trigger('submit')
    await flushPromises()
    expect(api.createExpense.mock.calls[0][0].amount).toBe(1234567)
    expect(amount.element.value).toBe('')
  })

  it('금액 가운데를 고쳐도 커서가 끝으로 가지 않음', async () => {
    api.fetchExpenses.mockResolvedValue(page([]))
    const w = await render()
    const amount = w.find('[data-test=amount]')
    amount.element.value = '19,234' // '1,234' 의 1 뒤에 9 를 넣은 직후
    amount.element.setSelectionRange(2, 2)
    await amount.trigger('input')
    expect(amount.element.value).toBe('19,234')
    expect(amount.element.selectionStart).toBe(2)
  })

  it('금액이 0이거나 1억을 넘으면 저장하지 않고 알림', async () => {
    api.fetchExpenses.mockResolvedValue(page([]))
    const w = await render()
    const form = w.find('form')
    await form.find('select').setValue(1)
    await form.find('input[maxlength="50"]').setValue('점심')
    for (const [value, message] of [['0', '금액은 1 이상으로 입력해 주세요.'], ['100000001', '금액은 100,000,000 이하로 입력해 주세요.'], ['', '금액을 입력해 주세요.']]) {
      await form.find('[data-test=amount]').setValue(value)
      await form.trigger('submit')
      expect(w.get('[data-test=form-alert]').text()).toBe(message)
    }
    expect(api.createExpense).not.toHaveBeenCalled()
  })

  it('수정은 목록의 그 자리에서 하고 화면을 올리지 않음', async () => {
    const scroll = vi.spyOn(window, 'scrollTo').mockImplementation(() => {})
    api.fetchExpenses.mockResolvedValue(page([expense(1), { ...expense(2), amount: 12000 }]))
    api.updateExpense.mockResolvedValueOnce({ data: {} })
    const w = await render()
    await w.findAll('button').filter((b) => b.text() === '수정')[1].trigger('click')
    const row = w.get('[data-test=edit-row]')
    expect(row.get('[data-test=amount]').element.value).toBe('12,000')
    await row.get('[data-test=amount]').setValue('13500')
    await row.get('form').trigger('submit')
    await flushPromises()
    expect(api.updateExpense).toHaveBeenCalledWith(2, expect.objectContaining({ title: '기록 2', amount: 13500 }))
    expect(w.find('[data-test=edit-row]').exists()).toBe(false)
    expect(scroll).not.toHaveBeenCalled()
    scroll.mockRestore()
  })
})
