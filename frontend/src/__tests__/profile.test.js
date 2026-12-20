import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'

const route = { params: { username: 'me' } }
vi.mock('vue-router', () => ({ useRoute: () => route }))
const auth = { user: { username: 'me' }, isLoggedIn: true }
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/api/accounts', () => ({
  fetchProfile: vi.fn(), fetchFollowers: vi.fn(), fetchFollowings: vi.fn(), follow: vi.fn(), unfollow: vi.fn(),
}))
vi.mock('@/api/challenges', () => ({ fetchChallenges: vi.fn(), fetchAuthoredPosts: vi.fn() }))

const { fetchProfile } = await import('@/api/accounts')
const { fetchChallenges, fetchAuthoredPosts } = await import('@/api/challenges')
const { default: ProfileView } = await import('@/views/ProfileView.vue')

const page = (results) => ({ data: { results, next: null, previous: null, count: results.length } })
const challenge = (id, title) => ({
  id, title, what: 'x', category_name: '카페·간식', status: 'ongoing', start_on: '2026-12-01', end_on: '2026-12-14',
  duration_days: 14, target_amount: null, target_text: '', member_count: 2, max_members: null, like_count: 0,
  post_count: 0, is_recruiting: true, is_member: true,
})

async function render() {
  const w = mount(ProfileView, { global: { stubs: { RouterLink: RouterLinkStub, TypeCharacter: true, UserAvatar: true, UserLink: true } } })
  await flushPromises()
  return w
}

describe('프로필 목록 탭', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    route.params = { username: 'me' }
    fetchProfile.mockResolvedValue({ data: { username: 'me', nickname: '나', bio: '', follower_count: 0, following_count: 0, challenge_count: 1 } })
    fetchChallenges.mockResolvedValue(page([challenge(1, '함께 아끼기')]))
    fetchAuthoredPosts.mockResolvedValue(page([{
      id: 9, challenge: 1, challenge_title: '함께 아끼기', title: '3일차 인증', content: '오늘도 커피 안 삼', is_private: false,
      like_count: 2, comment_count: 1, created_at: new Date().toISOString(),
    }]))
  })

  it('처음에는 참여한 챌린지를 보여 주고, 내 프로필에는 좋아요한 챌린지 탭이 있음', async () => {
    const w = await render()
    expect(fetchChallenges).toHaveBeenLastCalledWith({ member: 'me', page: 1 })
    expect(w.findAll('[data-test=profile-tabs] button').map((b) => b.text())).toEqual(['참여한 챌린지', '만든 챌린지', '좋아요한 챌린지', '작성한 글'])
    await w.get('[data-test=tab-liked]').trigger('click')
    await flushPromises()
    expect(fetchChallenges).toHaveBeenLastCalledWith({ liked: true, page: 1 })
    await w.get('[data-test=tab-created]').trigger('click')
    await flushPromises()
    expect(fetchChallenges).toHaveBeenLastCalledWith({ creator: 'me', page: 1 })
  })

  it('작성한 글은 어느 챌린지에 쓴 글인지와 함께 보여 줌', async () => {
    const w = await render()
    await w.get('[data-test=tab-posts]').trigger('click')
    await flushPromises()
    expect(fetchAuthoredPosts).toHaveBeenCalledWith('me', 1)
    const text = w.get('[data-test=authored-posts]').text()
    expect(text).toContain('3일차 인증')
    expect(text).toContain('함께 아끼기')
  })

  it('남의 프로필에는 좋아요한 챌린지 탭이 없음', async () => {
    route.params = { username: 'other' }
    fetchChallenges.mockResolvedValue(page([]))
    const w = await render()
    expect(w.find('[data-test=tab-liked]').exists()).toBe(false)
    expect(w.get('[data-test=tab-empty]').text()).toBe('참여 중인 챌린지가 없어요.')
  })
})
