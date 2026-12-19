import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'

vi.mock('vue-router', () => ({ useRoute: () => ({ query: {} }) }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ isLoggedIn: true, user: { username: 'me' } }) }))
vi.mock('@/api/ledger', () => ({ fetchCategories: vi.fn().mockResolvedValue({ data: [] }) }))
vi.mock('@/api/challenges', () => ({
  fetchChallenges: vi.fn().mockResolvedValue({ data: { results: [], next: null, previous: null, count: 0 } }),
  fetchRecommendations: vi.fn().mockResolvedValue({ data: [{ id: 1, title: '카페 주 3회', reason: "'코스 짜는 고양이' 유형에 추천하는 카페·간식 챌린지예요." }] }),
}))

const { default: ChallengeListView } = await import('@/views/ChallengeListView.vue')

describe('추천 챌린지', () => {
  it('제목을 맞추고 카드 아래에 추천 이유(MBTI·가계부)를 보여 줌', async () => {
    const w = mount(ChallengeListView, { global: { stubs: { RouterLink: RouterLinkStub, ChallengeCard: true, PageHeader: true } } })
    await flushPromises()
    expect(w.get('[data-test=recommended]').text()).toBe('나에게 맞는 추천 챌린지')
    expect(w.get('[data-test=recommend-reason]').text()).toContain('코스 짜는 고양이')
  })
})
