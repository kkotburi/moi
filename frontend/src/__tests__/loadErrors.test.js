import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'

const route = { params: { id: '7', postId: '3', username: 'me' }, query: {}, fullPath: '/challenges/7' }
vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ isLoggedIn: true, user: { id: 1, username: 'me' } }) }))
vi.mock('@/api/client', () => ({ default: {} }))
vi.mock('@/api/challenges')
vi.mock('@/api/accounts')
vi.mock('@/api/prices')

const challenges = await import('@/api/challenges')
const { fetchProfile } = await import('@/api/accounts')
const { fetchProduct } = await import('@/api/prices')
const { loadErrorMessage } = await import('@/utils/error')
const views = {
  챌린지: [(await import('@/views/ChallengeDetailView.vue')).default, challenges.fetchChallenge],
  글: [(await import('@/views/ChallengePostView.vue')).default, challenges.fetchChallengePost],
  사용자: [(await import('@/views/ProfileView.vue')).default, fetchProfile],
  상품: [(await import('@/views/ProductDetailView.vue')).default, fetchProduct],
}

const failed = (status) => ({ isAxiosError: true, ...(status && { response: { status, data: '<html>' } }) })
const empty = { data: { results: [], next: null, previous: null, count: 0 } }
const CHALLENGE = {
  id: 7, title: '커피 줄이기', what: '커피', category_name: '카페·간식', description: '', status: 'ongoing', creator: { id: 2, username: 'you' },
  created_at: '2026-12-10T09:00:00+09:00', start_on: '2026-12-10', end_on: '2026-12-31', duration_days: 22, target_amount: 30000, target_text: '',
  max_members: null, member_count: 1, like_count: 0, post_count: 0, is_member: false, is_liked: false, is_solo: false, is_recruiting: true,
  rule_type: '', has_calendar: false,
}

async function render(view) {
  const stubs = { RouterLink: RouterLinkStub, UserAvatar: true, UserLink: true, TypeCharacter: true }
  const w = mount(view, { global: { stubs } })
  await flushPromises()
  return w
}
const retryButton = (w) => w.findAll('button').find((b) => b.text() === '다시 시도')

beforeEach(() => {
  vi.resetAllMocks()
  challenges.fetchMembers.mockResolvedValue({ data: [] })
  for (const fn of [challenges.fetchChallengePosts, challenges.fetchChallenges, challenges.fetchAuthoredPosts]) fn.mockResolvedValue(empty)
})
afterEach(() => vi.restoreAllMocks())

describe('불러오지 못한 이유를 구분해서 알려 줌', () => {
  it.each(Object.keys(views))('%s: 서버 오류면 없다고 하지 않고 다시 시도할 수 있음', async (name) => {
    const [view, fetchIt] = views[name]
    fetchIt.mockRejectedValue(failed(500))
    const w = await render(view)
    expect(w.text()).toContain('서버에 문제가 생겨')
    expect(w.text()).not.toContain('찾을 수 없어요')
    await retryButton(w).trigger('click')
    expect(fetchIt).toHaveBeenCalledTimes(2)
  })

  it.each(Object.keys(views))('%s: 정말 없으면 찾을 수 없다고만 함', async (name) => {
    const [view, fetchIt] = views[name]
    fetchIt.mockRejectedValue(failed(404))
    const w = await render(view)
    expect(w.text()).toContain('찾을 수 없어요.')
    expect(retryButton(w)).toBeUndefined()
  })

  it('다시 시도해서 되면 챌린지를 보여 줌', async () => {
    challenges.fetchChallenge.mockRejectedValueOnce(failed(502)).mockResolvedValue({ data: CHALLENGE })
    const w = await render(views.챌린지[0])
    await retryButton(w).trigger('click')
    await flushPromises()
    expect(w.text()).toContain('커피 줄이기')
    expect(w.text()).not.toContain('응답하지 않아요')
  })

  it('좋아요 뒤 새로 불러오기만 실패하면 보던 챌린지는 남기고 위에 알림', async () => {
    challenges.fetchChallenge.mockResolvedValueOnce({ data: CHALLENGE }).mockRejectedValue(failed(500))
    challenges.likeChallenge.mockResolvedValue({})
    const w = await render(views.챌린지[0])
    await w.get('.like-btn').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('커피 줄이기')
    expect(w.get('.alert-warning').text()).toContain('서버에 문제가 생겨 챌린지를 불러오지 못했어요.')
  })

  it('상황별 문구', () => {
    expect(loadErrorMessage(failed(401), '글')).toContain('로그인이 끝났어요')
    expect(loadErrorMessage(failed(503), '글')).toContain('서버가 잠시 응답하지 않아요')
    expect(loadErrorMessage(failed(), '글')).toContain('서버에 연결하지 못했어요')
    vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(false)
    expect(loadErrorMessage(failed(), '글')).toContain('인터넷 연결이 끊겼어요')
  })
})
