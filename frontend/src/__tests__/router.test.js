import { beforeEach, expect, it, vi } from 'vitest'

const auth = { isLoggedIn: false, user: null, loadMe: vi.fn() }
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
const blank = { default: { template: '<div />' } }
vi.mock('@/views/HomeView.vue', () => blank)
vi.mock('@/views/LoginView.vue', () => blank)
vi.mock('@/views/LedgerView.vue', () => blank)
vi.mock('@/views/MbtiView.vue', () => blank)
vi.mock('@/views/MbtiQuizView.vue', () => blank)

const { default: router } = await import('@/router')
window.scrollTo = vi.fn()

beforeEach(async () => {
  auth.isLoggedIn = false
  await router.push('/')
})

it('로그인 전에 소비 MBTI 를 누르면 로그인 화면 대신 간이 검사로', async () => {
  await router.push('/mbti')
  expect(router.currentRoute.value.fullPath).toBe('/mbti/quiz')
})

it('로그인했으면 내 결과 화면 그대로', async () => {
  Object.assign(auth, { isLoggedIn: true, user: {} })
  await router.push('/mbti')
  expect(router.currentRoute.value.name).toBe('mbti')
})

it('내 기록이 필요한 다른 화면은 그대로 로그인으로', async () => {
  await router.push('/ledger')
  expect(router.currentRoute.value.fullPath).toBe('/login?next=/ledger')
})
