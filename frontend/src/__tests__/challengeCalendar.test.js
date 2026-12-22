import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const push = vi.fn()
vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('@/api/challenges', () => ({
  fetchChallengeLogs: vi.fn(), saveChallengeLog: vi.fn(), deleteChallengeLog: vi.fn(), fetchLedgerSuggestion: vi.fn(),
  previewRule: vi.fn(), createChallenge: vi.fn(),
}))
vi.mock('@/utils/format', async (original) => ({ ...(await original()), today: () => '2026-12-19' }))

const api = await import('@/api/challenges')
const { default: ChallengeCalendar } = await import('@/components/ChallengeCalendar.vue')
const { default: ChallengeCreatePanel } = await import('@/components/ChallengeCreatePanel.vue')

const RULE = { type: 'max_unit_price', value: 3000, text: '카페·간식 결제 1건 3,000원 이하', value_label: '그날 가장 비싼 결제 1건 (원)', value_max: 100000000 }
const logs = (records, summary = {}) => ({
  data: {
    rule: RULE, records,
    summary: { first_day: '2026-12-15', last_day: '2026-12-19', total_days: 14, challenge_days: 14, success_days: 0, failed_days: 0, missing_days: 5, progress: 0, ...summary },
  },
})

async function renderCalendar() {
  const w = mount(ChallengeCalendar, { props: { challengeId: 7, startOn: '2026-12-15', endOn: '2026-12-28' } })
  await flushPromises()
  return w
}
const day = (w, iso) => w.get(`[data-date="${iso}"]`)

describe('성공 캘린더', () => {
  beforeEach(() => vi.clearAllMocks())

  it('서버가 준 성공·미달성 상태를 표시하고 기록 가능한 날만 누를 수 있음', async () => {
    api.fetchChallengeLogs.mockResolvedValue(logs(
      [{ date: '2026-12-16', value: 3000, success: true }, { date: '2026-12-17', value: 3001, success: false }],
      { success_days: 1, failed_days: 1, missing_days: 3, progress: 0.0714 },
    ))
    const w = await renderCalendar()
    expect(w.get('[data-test=month]').text()).toBe('2026년 12월')
    expect(day(w, '2026-12-16').classes()).toContain('ok')
    expect(day(w, '2026-12-17').classes()).toContain('no')
    expect(day(w, '2026-12-19').classes()).toContain('today')
    expect(day(w, '2026-12-14').attributes('disabled')).toBeDefined() // 시작 전
    expect(day(w, '2026-12-20').attributes('disabled')).toBeDefined() // 미래
    expect(w.get('[data-test=success]').text()).toBe('1 / 14일')
    expect(w.get('[data-test=counts]').text()).toBe('성공 1일 · 미달성 1일 · 미기록 3일')
    expect(w.get('[data-test=passed]').text()).toBe('내 참여 기간 14일 중 5일 지남')
  })

  it('일주일·기간 전체 목표는 지금까지 더한 값과 남은 값을 보여 줌', async () => {
    const weekly = logs([{ date: '2026-12-16', value: 2, success: true }], { usage: { span: 'week', used: 2, limit: 3 } })
    weekly.data.rule = { type: 'max_count', value: 3, span: 'week', text: '카페·간식 일주일에 3회 이하', value_label: '그날 결제 횟수 (회)', value_max: 100 }
    api.fetchChallengeLogs.mockResolvedValue(weekly)
    let w = await renderCalendar()
    expect(w.get('[data-test=usage]').text()).toContain('이번 주 목표2회 / 3회')
    expect(w.get('[data-test=usage]').text()).toContain('1회 남았어요')

    const total = logs([], { usage: { span: 'total', used: 12000, limit: 10000 } })
    total.data.rule = { type: 'max_daily_amount', value: 10000, span: 'total', text: '카페·간식 기간 동안 10,000원 이하', value_label: '그날 지출 합계 (원)', value_max: 100000000 }
    api.fetchChallengeLogs.mockResolvedValue(total)
    w = await renderCalendar()
    expect(w.get('[data-test=usage]').text()).toContain('2,000원 넘었어요')
  })

  it('날짜를 눌러 값을 저장하면 다시 불러와 반영함', async () => {
    api.fetchChallengeLogs.mockResolvedValueOnce(logs([]))
      .mockResolvedValueOnce(logs([{ date: '2026-12-18', value: 0, success: true }], { success_days: 1, missing_days: 4 }))
    api.saveChallengeLog.mockResolvedValue({ data: {} })
    const w = await renderCalendar()
    await day(w, '2026-12-18').trigger('click')
    await w.get('#log-value').setValue('0')
    await w.get('form.editor').trigger('submit')
    await flushPromises()
    expect(api.saveChallengeLog).toHaveBeenCalledWith(7, '2026-12-18', 0)
    expect(day(w, '2026-12-18').classes()).toContain('ok')
    expect(w.get('[data-test=saved]').text()).toBe('저장했어요.') // 입력 칸은 그대로 있음
    expect(w.get('#log-value').element.value).toBe('0')
  })

  it('입력 칸은 처음부터 보이고 오늘이 골라져 있음. 날짜를 누르면 그 날짜로 바뀜', async () => {
    api.fetchChallengeLogs.mockResolvedValue(logs([{ date: '2026-12-16', value: 3000, success: true }]))
    const w = await renderCalendar()
    const label = () => w.get('label[for=log-value]').text()
    expect(label()).toContain('2026-12-19')
    await day(w, '2026-12-16').trigger('click')
    expect(label()).toContain('2026-12-16')
    expect(w.get('#log-value').element.value).toBe('3000')
    expect(w.find('[data-test=record]').exists()).toBe(false) // 기록하기 버튼 자리에 입력 칸이 있음
    await day(w, '2026-12-19').trigger('click')
    expect(label()).toContain('2026-12-19')
  })

  it('끝난 챌린지는 마지막 날, 기록할 수 있는 날이 없으면 안내', async () => {
    api.fetchChallengeLogs.mockResolvedValue(logs([], { last_day: '2026-12-17' }))
    expect((await renderCalendar()).get('label[for=log-value]').text()).toContain('2026-12-17')
    api.fetchChallengeLogs.mockResolvedValue(logs([], { first_day: '2026-12-25', last_day: null }))
    const w = await renderCalendar()
    expect(w.find('form.editor').exists()).toBe(false)
    expect(w.get('[data-test=no-day]').text()).toContain('2026-12-25부터')
  })

  it('가계부에서 불러오면 값을 채우고 근거를 보여 주지만 저장은 하지 않음', async () => {
    api.fetchChallengeLogs.mockResolvedValue(logs([]))
    api.fetchLedgerSuggestion.mockResolvedValue({ data: {
      date: '2026-12-18', value: 4500, count: 2, success: false, basis: '카페·간식 가계부 2건 기준',
      expenses: [{ title: '라떼', amount: 4500 }, { title: '쿠키', amount: 2000 }],
    } })
    const w = await renderCalendar()
    await day(w, '2026-12-18').trigger('click')
    await w.get('[data-test=import-ledger]').trigger('click')
    await flushPromises()
    expect(api.fetchLedgerSuggestion).toHaveBeenCalledWith(7, '2026-12-18')
    expect(w.get('#log-value').element.value).toBe('4500')
    expect(w.get('[data-test=suggestion]').text()).toContain('미달성 예상')
    expect(api.saveChallengeLog).not.toHaveBeenCalled()
  })

  it('빈 값이나 음수는 보내지 않음', async () => {
    api.fetchChallengeLogs.mockResolvedValue(logs([]))
    const w = await renderCalendar()
    await day(w, '2026-12-19').trigger('click')
    await w.get('#log-value').setValue('-1')
    await w.get('form.editor').trigger('submit')
    expect(api.saveChallengeLog).not.toHaveBeenCalled()
    expect(w.text()).toContain('0 이상의 정수')
  })
})

describe('챌린지 만들기 패널', () => {
  beforeEach(() => vi.clearAllMocks())

  it('기간을 바꾸면 서버에서 예상 절약액을 받고, 규칙과 기간으로 챌린지를 만듦', async () => {
    api.previewRule.mockImplementation((body) => Promise.resolve({ data: { result: { challenge_saving: body.challenge_days * 1000 } } }))
    api.createChallenge.mockResolvedValue({ data: { id: 9 } })
    const request = { category: 4, start: '2026-11-20', end: '2026-12-19', rule_type: 'max_count', rule_value: 0 }
    const w = mount(ChallengeCreatePanel, { props: { request, ruleText: '카페·간식 결제 없는 날' } })
    await flushPromises()
    expect(api.previewRule).toHaveBeenLastCalledWith({ ...request, challenge_days: 14 })
    expect(w.get('[data-test=challenge-saving]').text()).toBe('약 14,000원')

    await w.findAll('button').find((b) => b.text() === '7일').trigger('click')
    await w.findAll('button').find((b) => b.text() === '혼자 하기').trigger('click')
    await flushPromises()
    expect(w.get('[data-test=challenge-saving]').text()).toBe('약 7,000원')

    await w.get('form').trigger('submit')
    await flushPromises()
    expect(api.createChallenge).toHaveBeenCalledWith({
      title: '카페·간식 결제 없는 날', category: 4, rule_type: 'max_count', rule_value: 0,
      start_on: '2026-12-19', end_on: '2026-12-25', is_solo: true, is_recruiting: false, max_members: 1,
    })
    expect(push).toHaveBeenCalledWith({ name: 'challenge', params: { id: 9 }, query: { tab: 'calendar' } }) // 만든 뒤 바로 기록하러
  })

  it('이름이 공백뿐이면 만들지 않음', async () => {
    api.previewRule.mockResolvedValue({ data: { result: { challenge_saving: 0 } } })
    const w = mount(ChallengeCreatePanel, { props: { request: { category: 4 }, ruleText: 'x' } })
    await flushPromises()
    await w.get('#challenge-title').setValue('   ')
    await w.get('form').trigger('submit')
    expect(api.createChallenge).not.toHaveBeenCalled()
    expect(w.text()).toContain('이름을 입력')
  })
})
