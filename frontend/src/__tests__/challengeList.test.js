import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'

const route = reactive({ name: 'challenges', query: {} })
const replace = vi.fn(({ query }) => { route.query = query })
vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ replace }) }))
vi.mock('@/stores/auth', () => ({ useAuthStore: () => ({ isLoggedIn: true }) }))
vi.mock('@/api/ledger', () => ({ fetchCategories: vi.fn().mockResolvedValue({ data: [{ id: 4, name: '카페·간식' }] }) }))
vi.mock('@/api/challenges', () => ({ fetchChallenges: vi.fn(), fetchRecommendations: vi.fn().mockResolvedValue({ data: [] }) }))

const { fetchChallenges } = await import('@/api/challenges')
const { default: ChallengeListView } = await import('@/views/ChallengeListView.vue')

async function render(query = {}) {
  route.query = query
  const w = mount(ChallengeListView, { global: { stubs: { RouterLink: true, PageHeader: true } } })
  await flushPromises()
  return w
}
enableAutoUnmount(afterEach)
const lastParams = () => fetchChallenges.mock.calls.at(-1)[0]

describe('챌린지 목록 조건', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    fetchChallenges.mockResolvedValue({ data: { results: [], next: null, previous: null, count: 0 } })
  })

  it('고른 조건을 주소에 남기고, 그 주소로 오면 그대로 불러옴', async () => {
    const w = await render()
    expect(lastParams()).toEqual({ ordering: 'latest', page: 1, recruiting: 'true' })
    await w.findAll('.chip')[1].trigger('click')
    await w.get('[data-test=ordering]').setValue('popular')
    await flushPromises()
    expect(route.query).toEqual({ category: '4', ordering: 'popular' })

    await render({ category: '4', ordering: 'popular', recruiting: 'false', q: '커피', page: '2' })
    expect(lastParams()).toEqual({ category: 4, ordering: 'popular', q: '커피', page: 2 })
  })

  it("'내가 참여한'을 켜면 '참여 가능한 것만'을 끔", async () => {
    const w = await render()
    await w.get('#joined').setValue(true)
    await flushPromises()
    expect(lastParams()).toEqual({ ordering: 'latest', page: 1, joined: 'true' })
    expect(w.get('#recruiting').element.checked).toBe(false)
    expect(route.query).toEqual({ joined: 'true' })
  })

  it('같은 화면에서 주소의 조건이 사라지면(메뉴를 다시 누름) 기본 조건으로', async () => {
    await render({ category: '4' })
    const before = fetchChallenges.mock.calls.length
    route.query = {}
    await flushPromises()
    expect(fetchChallenges.mock.calls.length).toBe(before + 1)
    expect(lastParams()).toEqual({ ordering: 'latest', page: 1, recruiting: 'true' })
  })
})
