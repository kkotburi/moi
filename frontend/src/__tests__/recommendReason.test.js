import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'

vi.mock('vue-router', () => ({ useRoute: () => ({ name: 'challenges', query: {} }), useRouter: () => ({ replace: vi.fn() }) }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ isLoggedIn: true, user: { username: 'me' } }) }))
vi.mock('@/api/ledger', () => ({ fetchCategories: vi.fn().mockResolvedValue({ data: [] }) }))
vi.mock('@/api/challenges', () => ({
  fetchChallenges: vi.fn().mockResolvedValue({ data: { results: [], next: null, previous: null, count: 0 } }),
  fetchRecommendations: vi.fn().mockResolvedValue({ data: [{
    id: 1, title: '카페 주 3회', what: '카페', category_name: '카페·간식', status: 'ongoing', start_on: '2026-12-01', end_on: '2026-12-14',
    duration_days: 14, target_amount: null, target_text: '', member_count: 1, max_members: null, like_count: 0, post_count: 0,
    is_recruiting: true, is_member: false, reason: "'특별한 하루 예약하는 고양이' 유형에 추천하는 카페·간식 챌린지예요.",
  }] }),
}))

const { default: ChallengeListView } = await import('@/views/ChallengeListView.vue')

describe('추천 챌린지', () => {
  it('제목을 맞추고 카드 안에 추천 이유(MBTI·가계부)를 한 번만 보여 줌', async () => {
    const w = mount(ChallengeListView, { global: { stubs: { RouterLink: RouterLinkStub, PageHeader: true } } })
    await flushPromises()
    expect(w.get('[data-test=recommended]').text()).toBe('나에게 맞는 추천 챌린지')
    expect(w.get('[data-test=recommend-reason]').text()).toContain('특별한 하루 예약하는 고양이')
    expect(w.text().split('특별한 하루 예약하는 고양이').length).toBe(2)
  })
})
