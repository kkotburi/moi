import { expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ isLoggedIn: true, user: { username: 'demo' } }) }))
vi.mock('@/api/ledger', () => ({ fetchSummary: vi.fn().mockResolvedValue({ data: { total: 0, count: 0, by_category: [] } }) }))
vi.mock('@/api/challenges', () => ({ fetchChallenges: vi.fn(), fetchRecommendations: vi.fn().mockResolvedValue({ data: [] }) }))
const { fetchChallenges } = await import('@/api/challenges')
const { default: HomeView } = await import('@/views/HomeView.vue')

it('참여한 챌린지 중 진행 중인 것만 세고, 여러 쪽이면 끝까지 셈', async () => {
  const pages = { 1: ['ongoing', 'ended', 'upcoming'], 2: ['ongoing'] }
  fetchChallenges.mockImplementation(({ joined, page }) => Promise.resolve({ data: joined
    ? { count: 4, next: page === 1 ? 'next' : null, results: pages[page].map((status) => ({ status })) }
    : { count: 0, next: null, results: [] } }))
  const w = mount(HomeView, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
  await flushPromises()
  expect(w.get('[data-test=joined-link]').text()).toContain('진행 중인 챌린지2개')
})
