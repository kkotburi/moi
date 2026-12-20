import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const route = { params: { id: '7' }, query: {}, fullPath: '/challenges/7' }
vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ push: vi.fn(), replace: vi.fn() }) }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ isLoggedIn: true, user: { id: 1 } }) }))
vi.mock('@/api/challenges', () => ({
  createChallengePost: vi.fn(), deleteChallenge: vi.fn(), fetchChallenge: vi.fn(), fetchChallengePosts: vi.fn(), fetchMembers: vi.fn(),
  joinChallenge: vi.fn(), leaveChallenge: vi.fn(), likeChallenge: vi.fn(), unlikeChallenge: vi.fn(),
}))

const api = await import('@/api/challenges')
const { default: ChallengeDetailView } = await import('@/views/ChallengeDetailView.vue')

const CHALLENGE = {
  id: 7, title: '커피', what: '카페 음료', category_name: '카페·간식', description: '', status: 'ongoing', creator: { id: 1, username: 'me' },
  created_at: '2026-12-10T09:00:00+09:00', start_on: '2026-12-10', end_on: '2026-12-31', duration_days: 22,
  target_amount: 30000, target_text: '', max_members: null, member_count: 1, like_count: 0, post_count: 0,
  is_member: true, is_liked: false, is_solo: false, is_recruiting: true, rule_type: '', has_calendar: true,
}

async function render(extra = {}) {
  api.fetchChallenge.mockResolvedValue({ data: { ...CHALLENGE, ...extra } })
  const stubs = { RouterLink: { template: '<a><slot /></a>' }, ChallengeCalendar: true, UserAvatar: true, UserLink: true }
  const w = mount(ChallengeDetailView, { global: { stubs } })
  await flushPromises()
  return w
}

describe('챌린지 상세', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.fetchMembers.mockResolvedValue({ data: [] })
    api.fetchChallengePosts.mockResolvedValue({ data: { results: [], next: null, previous: null } })
  })

  it('좋아요를 보내는 동안 좋아요만 잠그고 삭제 버튼은 그대로 둠', async () => {
    let done
    api.likeChallenge.mockReturnValueOnce(new Promise((r) => { done = r }))
    const w = await render()
    const remove = w.findAll('button').find((b) => b.text() === '삭제')
    await w.get('.like-btn').trigger('click')
    await w.get('.like-btn').trigger('click')
    expect(api.likeChallenge).toHaveBeenCalledTimes(1)
    expect(w.get('.like-btn').attributes('disabled')).toBeDefined()
    expect(remove.attributes('disabled')).toBeUndefined()
    done({})
    await flushPromises()
    expect(w.get('.like-btn').attributes('disabled')).toBeUndefined()
  })

  it('직접 만든 챌린지도 목표가 있으면 성공 캘린더 탭이 있고, 목표 없는 예전 챌린지는 없음', async () => {
    expect((await render()).find('[data-test=tab-calendar]').exists()).toBe(true)
    expect((await render({ has_calendar: false })).find('[data-test=tab-calendar]').exists()).toBe(false)
  })
})
