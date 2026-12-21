import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const route = { params: {} }
vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ push: vi.fn() }) }))
vi.mock('@/api/challenges', () => ({ createChallenge: vi.fn(), fetchChallenge: vi.fn(), updateChallenge: vi.fn() }))
vi.mock('@/api/ledger', () => ({ fetchCategories: vi.fn() }))

const { createChallenge, fetchChallenge, updateChallenge } = await import('@/api/challenges')
const { fetchCategories } = await import('@/api/ledger')
const { default: ChallengeFormView } = await import('@/views/ChallengeFormView.vue')

const CATEGORIES = [{ id: 1, code: 'eating_out', name: '외식' }, { id: 4, code: 'cafe', name: '카페·간식' }]

async function render() {
  const w = mount(ChallengeFormView, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
  await flushPromises()
  return w
}

describe('혼자 하기 → 함께하기', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    route.params = { id: '40' }
    fetchCategories.mockResolvedValue({ data: CATEGORIES })
  })

  it('혼자 하던 챌린지에서 혼자 하기를 끄면 글이 공개된다고 알림', async () => {
    fetchChallenge.mockResolvedValue({ data: {
      id: 40, title: '혼자 커피', category: 4, what: 'x', description: '', start_on: '2026-12-19', end_on: '2026-12-25',
      target_amount: null, target_text: '', max_members: 1, is_recruiting: false, is_solo: true, post_count: 3,
    } })
    const w = await render()
    expect(w.find('[data-test=public-notice]').exists()).toBe(false)
    await w.get('#solo').setValue(false)
    expect(w.get('[data-test=public-notice]').text()).toContain('지금까지 쓴 게시판 글 3개가 다른 사람에게 공개돼요.')
    await w.get('#solo').setValue(true)
    expect(w.find('[data-test=public-notice]').exists()).toBe(false)
  })

  it('함께하기로 바꾸면 모집을 켜서 저장함 (끄면 끈 대로)', async () => {
    fetchChallenge.mockResolvedValue({ data: {
      id: 40, title: '혼자 커피', category: 4, what: 'x', description: '', start_on: '2026-12-19', end_on: '2026-12-25',
      target_amount: 30000, target_text: '', max_members: 1, is_recruiting: false, is_solo: true, post_count: 0, has_calendar: true,
    } })
    updateChallenge.mockResolvedValue({ data: { id: 40 } })
    const w = await render()
    await w.get('#solo').setValue(false)
    expect(w.get('#recruit').element.checked).toBe(true)
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(updateChallenge.mock.calls[0][1]).toMatchObject({ is_solo: false, is_recruiting: true, max_members: null })
  })

  it('글이 없으면 개수 없이 알림', async () => {
    fetchChallenge.mockResolvedValue({ data: {
      id: 40, title: '혼자 커피', category: 4, what: 'x', description: '', start_on: '2026-12-19', end_on: '2026-12-25',
      target_amount: null, target_text: '', max_members: 1, is_recruiting: false, is_solo: true, post_count: 0,
    } })
    const w = await render()
    await w.get('#solo').setValue(false)
    expect(w.get('[data-test=public-notice]').text()).toContain('지금까지 쓴 게시판 글이 다른 사람에게 공개돼요.')
  })
})

describe('챌린지 만들기: 모임 설정 칸은 숨기지 않고 못 쓰게만 함', () => {
  it('혼자 하기를 켜고 꺼도 칸이 그대로 있고, 못 쓰는 정원은 검사하지 않음', async () => {
    vi.clearAllMocks()
    route.params = {}
    fetchCategories.mockResolvedValue({ data: CATEGORIES })
    createChallenge.mockResolvedValue({ data: { id: 50 } })
    const w = await render()
    const off = (sel) => w.get(sel).attributes('disabled') !== undefined
    expect(off('[data-test=max-members]')).toBe(true) // 제한 없음
    await w.findAll('.chip').find((c) => c.text() === '인원 정하기').trigger('click')
    expect(off('[data-test=max-members]')).toBe(false)
    await w.get('#solo').setValue(true)
    expect(off('[data-test=max-members]')).toBe(true)
    expect(off('#recruit')).toBe(true)
    expect(w.get('#recruit').element.checked).toBe(false)
    await w.get('[data-test=category]').setValue(4)
    await w.get('input[maxlength="50"]').setValue('혼자')
    await w.get('input[maxlength="100"]').setValue('커피')
    await w.get('[data-test=target-amount]').setValue(30000)
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(createChallenge.mock.calls[0][0]).toMatchObject({ is_solo: true, max_members: 1, is_recruiting: false })
  })
})

describe('챌린지 만들기: 카테고리 필수', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    route.params = {}
  })

  it("'전체' 없이 고르라는 안내만 있고, 고르지 않으면 서버에 보내지 않음", async () => {
    fetchCategories.mockResolvedValue({ data: CATEGORIES })
    const w = await render()
    const options = w.get('[data-test=category]').findAll('option')
    expect(options.map((o) => o.text())).toEqual(['카테고리를 골라 주세요', '외식', '카페·간식'])
    expect(options[0].attributes('disabled')).toBeDefined()
    await w.get('form').trigger('submit')
    expect(w.get('[data-test=form-alert]').text()).toBe('제목을 입력해 주세요.') // 위에서부터 첫 문제 하나
    await w.get('input[maxlength="50"]').setValue('커피 줄이기')
    await w.get('form').trigger('submit')
    expect(createChallenge).not.toHaveBeenCalled()
    expect(w.get('[data-test=form-alert]').text()).toBe('카테고리를 골라 주세요.')
  })

  it('카테고리 목록을 못 불러오면 저장을 막고 다시 시도할 수 있음', async () => {
    fetchCategories.mockRejectedValueOnce(new Error('down')).mockResolvedValueOnce({ data: CATEGORIES })
    const w = await render()
    expect(w.get('button[type=submit]').attributes('disabled')).toBeDefined()
    await w.get('[data-test=category-error] button').trigger('click')
    await flushPromises()
    expect(w.find('[data-test=category-error]').exists()).toBe(false)
    expect(w.get('button[type=submit]').attributes('disabled')).toBeUndefined()
  })

  it("예전 '전체' 챌린지를 고치면 카테고리를 고르라고 안내함", async () => {
    route.params = { id: '31' }
    fetchCategories.mockResolvedValue({ data: CATEGORIES })
    fetchChallenge.mockResolvedValue({ data: {
      id: 31, title: '옛 챌린지', category: null, what: 'x', description: '', start_on: '2026-12-01', end_on: '2026-12-14',
      target_amount: null, target_text: '', max_members: null, is_recruiting: true, is_solo: false,
    } })
    const w = await render()
    expect(w.get('[data-test=legacy-all]').text()).toContain('카테고리를 골라야 저장돼요')
    await w.get('[data-test=category]').setValue(4)
    expect(w.find('[data-test=legacy-all]').exists()).toBe(false)
  })
})

describe('챌린지 만들기: 목표는 금액과 횟수 중 하나', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    route.params = {}
    fetchCategories.mockResolvedValue({ data: CATEGORIES })
    createChallenge.mockResolvedValue({ data: { id: 50 } })
  })

  async function fillBasics(w) {
    await w.get('[data-test=category]').setValue(4)
    await w.get('input[placeholder]').setValue('커피 줄이기') // 제목 칸 (첫 입력)
    await w.get('input[maxlength="100"]').setValue('카페 음료')
  }

  it('횟수를 고르면 기준과 횟수만 보내고 금액은 비움', async () => {
    const w = await render()
    await fillBasics(w)
    await w.get('[data-test=target-amount]').setValue(30000)
    await w.get('[data-test=goal-count]').trigger('click')
    expect(w.find('[data-test=target-amount]').exists()).toBe(false)
    await w.get('[data-test=unit-day]').trigger('click')
    expect(w.text()).toContain('하루')
    await w.get('[data-test=target-count]').setValue(1)
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(createChallenge.mock.calls[0][0]).toMatchObject({ target_amount: null, target_count: 1, target_count_unit: 'day' })
  })

  it('금액을 고르면 횟수와 기준을 비워 보냄', async () => {
    const w = await render()
    await fillBasics(w)
    await w.get('[data-test=goal-count]').trigger('click')
    await w.get('[data-test=target-count]').setValue(3)
    await w.get('[data-test=goal-amount]').trigger('click')
    await w.get('[data-test=target-amount]').setValue(30000)
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(createChallenge.mock.calls[0][0]).toMatchObject({ target_amount: 30000, target_count: null, target_count_unit: '' })
  })

  it('횟수 목표 챌린지를 고치면 횟수 쪽이 골라져 있음', async () => {
    route.params = { id: '7' }
    fetchChallenge.mockResolvedValue({ data: {
      id: 7, title: '배달', category: 4, what: 'x', description: '', start_on: '2026-12-01', end_on: '2026-12-14',
      target_amount: null, target_text: '일주일에 2회 이하', target_count: 2, target_count_unit: 'week',
      max_members: null, is_recruiting: true, is_solo: false,
    } })
    const w = await render()
    expect(w.get('[data-test=goal-count]').classes()).toContain('active')
    expect(w.get('[data-test=target-count]').element.value).toBe('2')
    expect(w.get('[data-test=unit-week]').classes()).toContain('active')
  })
})

describe('챌린지 수정: 성공 판정 기준 고정', () => {
  const DATA = {
    id: 9, title: '커피', category: 4, what: 'x', description: '', start_on: '2026-12-19', end_on: '2026-12-25',
    target_amount: null, target_text: '', target_count: null, target_count_unit: '', max_members: null,
    is_recruiting: true, is_solo: false, rule_type: '', rule_text: '', has_calendar: true, has_logs: false,
  }
  beforeEach(() => {
    vi.clearAllMocks()
    route.params = { id: '9' }
    fetchCategories.mockResolvedValue({ data: CATEGORIES })
    updateChallenge.mockResolvedValue({ data: { id: 9 } })
  })

  it('규칙 챌린지는 목표 칸 대신 규칙을 보여 주고 목표를 보내지 않음', async () => {
    fetchChallenge.mockResolvedValue({ data: { ...DATA, rule_type: 'max_count', rule_value: 1, rule_text: '카페·간식 하루 1회 이하', target_text: '카페·간식 하루 1회 이하' } })
    const w = await render()
    expect(w.get('[data-test=rule-goal]').text()).toContain('카페·간식 하루 1회 이하')
    expect(w.find('[data-test=goal-type]').exists()).toBe(false)
    expect(w.get('[data-test=category]').attributes('disabled')).toBeDefined()
    await w.get('form').trigger('submit')
    await flushPromises()
    const body = updateChallenge.mock.calls[0][1]
    expect(body).not.toHaveProperty('target_count')
    expect(body).not.toHaveProperty('target_amount')
  })

  it('기록이 있으면 카테고리·시작일·목표를 잠그고 이유를 알림', async () => {
    fetchChallenge.mockResolvedValue({ data: { ...DATA, target_amount: 30000, has_logs: true } })
    const w = await render()
    for (const name of ['category', 'start-on', 'target-amount', 'goal-count']) {
      expect(w.get(`[data-test=${name}]`).attributes('disabled')).toBeDefined()
    }
    expect(w.get('[data-test=locked-note]').text()).toContain('카테고리·시작일·목표는 바꿀 수 없어요')
  })

  it('목표를 비우면 서버에 보내지 않고 알림', async () => {
    fetchChallenge.mockResolvedValue({ data: { ...DATA, target_amount: 30000 } })
    const w = await render()
    await w.get('[data-test=target-amount]').setValue('')
    await w.get('form').trigger('submit')
    expect(updateChallenge).not.toHaveBeenCalled()
    expect(w.text()).toContain('목표 금액을 입력해 주세요.')
  })
})
