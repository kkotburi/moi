import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'

vi.mock('vue-router', () => ({ useRouter: () => ({ push: vi.fn() }), useRoute: () => ({ query: {} }) }))
vi.mock('@/api/coach', () => ({ recommendChallenges: vi.fn() }))
vi.mock('@/api/challenges', () => ({
  previewRule: vi.fn(() => Promise.resolve({ data: { result: { challenge_saving: 1000 } } })), createChallenge: vi.fn(),
  fetchChallenge: vi.fn(),
}))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ user: { username: 'demo' } }) }))

const api = await import('@/api/coach')
const challengesApi = await import('@/api/challenges')
const { default: View } = await import('@/views/ChallengeRecommendView.vue')

const card = {
  rank: 1, candidate_id: 'cafe:max_unit_price:2200', category: { id: 4, code: 'cafe', name: '카페·간식' },
  rule_type: 'max_unit_price', rule_value: 2200, rule_text: '카페·간식 결제 1건 2,200원 이하',
  base_cost: 91000, expected_cost: 58800, saving: 32200, monthly_saving: 32200, assumption: '가정.',
  reason: '비싼 음료만 바꾸면 돼요', tips: ['작은 사이즈'], ai_written: true, joinable: [],
  request: { category: 4, start: '2026-11-20', end: '2026-12-19', rule_type: 'max_unit_price', rule_value: 2200 },
}
const response = (over = {}) => ({
  data: {
    status: 'ok', notice: '', summary: '카페에 많이 써요.', summary_by_ai: true, period: { start: '2026-11-20', end: '2026-12-19' },
    patterns: { count: 32, focus: ['cafe'], categories: [{ code: 'cafe', name: '카페·간식', share: 0.44, amount: 91000, count: 28, daily_count: 0.93, active_days: 14, median_unit: 3250, max_unit: 4500, impulse_rate: 0.69, top_weekday: '월', top_weekday_share: 0.2, change_rate: null }] },
    recommendations: [card], steps: [{ tool: 'analyze_spending_patterns', label: '소비 패턴 분석', ok: true }], usage: { ai_calls: 1 }, run_id: 3,
    ...over,
  },
})
const render = () => mount(View, { global: { stubs: { RouterLink: RouterLinkStub } } })

describe('AI 챌린지 추천', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    sessionStorage.clear()
  })

  it('추천 받기 → 서버 금액·이유·실행 단계를 보여 주고 만들기 패널을 엶', async () => {
    api.recommendChallenges.mockResolvedValue(response())
    const w = render()
    await w.get('[data-test=run]').trigger('click')
    await flushPromises()
    expect(api.recommendChallenges).toHaveBeenCalledWith(expect.any(String), expect.any(String))
    expect(w.get('[data-test=status]').text()).toBe('AI 추천')
    expect(w.get('[data-test=saving]').text()).toBe('32,200원')
    expect(w.get('[data-test=recommendation]').text()).toContain('비싼 음료만 바꾸면 돼요')
    expect(w.text()).toContain('보통 한 번에 3,250원')
    expect(w.get('[data-test=steps]').text()).toContain('실행 단계 1개')
    await w.get('[data-test=create]').trigger('click')
    expect(w.find('form.create').exists()).toBe(true)
  })

  it('AI 실패면 규칙 기반 표시와 안내, 기록 부족이면 카드 없이 안내', async () => {
    api.recommendChallenges.mockResolvedValueOnce(response({ status: 'fallback', notice: 'AI 서버에 연결하지 못해 규칙 기반 추천을 보여 줘요.', summary_by_ai: false }))
    const w = render()
    await w.get('[data-test=run]').trigger('click')
    await flushPromises()
    expect(w.get('[data-test=status]').text()).toBe('규칙 기반 추천')
    expect(w.get('[data-test=notice]').text()).toContain('규칙 기반')

    api.recommendChallenges.mockResolvedValueOnce(response({ status: 'insufficient', notice: '기록이 3건이에요.', recommendations: [], popular: [] }))
    await w.get('[data-test=run]').trigger('click')
    await flushPromises()
    expect(w.get('[data-test=status]').text()).toBe('기록 부족')
    expect(w.findAll('[data-test=recommendation]')).toHaveLength(0)
  })

  it('기록 부족이면 인기 모임을 챌린지 카드로 보여 줌', async () => {
    const full = { id: 7, title: '배달 없는 주', category_name: '배달', what: '배달 0회', status: 'ongoing', start_on: '2026-12-01', end_on: '2026-12-31', duration_days: 31, member_count: 5, max_members: null, like_count: 0, post_count: 0, is_recruiting: true }
    challengesApi.fetchChallenge.mockResolvedValue({ data: full })
    api.recommendChallenges.mockResolvedValueOnce(response({ status: 'insufficient', recommendations: [], popular: [{ id: 7, title: '배달 없는 주', category: '배달', member_count: 5 }] }))
    const w = render()
    await w.get('[data-test=run]').trigger('click')
    await flushPromises()
    expect(challengesApi.fetchChallenge).toHaveBeenCalledWith(7)
    expect(w.get('[data-test=popular]').text()).toContain('배달 없는 주')
  })

  it('다른 화면에 갔다가 돌아와도 마지막 추천 결과를 다시 보여 줌 (다시 요청하지 않음)', async () => {
    api.recommendChallenges.mockResolvedValueOnce(response())
    const first = render()
    await first.get('[data-test=run]').trigger('click')
    await flushPromises()
    first.unmount()

    const again = render()
    await flushPromises()
    expect(api.recommendChallenges).toHaveBeenCalledTimes(1)
    expect(again.get('[data-test=saving]').text()).toBe('32,200원')
    expect(again.get('[data-test=run]').text()).toContain('다시 추천 받기')
  })
})
