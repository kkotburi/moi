import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/router', () => ({ default: { currentRoute: { value: { meta: {} } }, push: vi.fn() } }))
vi.mock('@/api/accounts', () => ({ fetchMe: vi.fn() }))

const { fetchMe } = await import('@/api/accounts')
const { useAuthStore } = await import('@/stores/auth')

describe('로그인 유지', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    sessionStorage.setItem('moi-token', 'abc')
  })

  it('서버가 잠깐 꺼져도 로그인은 유지', async () => {
    fetchMe.mockRejectedValueOnce({ isAxiosError: true, response: { status: 502 } })
    const auth = useAuthStore()
    await auth.loadMe()
    expect(auth.isLoggedIn).toBe(true)
  })

  it('토큰이 만료되면(401) 로그아웃', async () => {
    fetchMe.mockRejectedValueOnce({ isAxiosError: true, response: { status: 401 } })
    const auth = useAuthStore()
    await auth.loadMe()
    expect(auth.isLoggedIn).toBe(false)
    expect(sessionStorage.getItem('moi-token')).toBeNull()
  })
})
