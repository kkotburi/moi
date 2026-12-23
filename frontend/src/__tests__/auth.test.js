import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

vi.mock('@/router', () => ({ default: { currentRoute: { value: { meta: {} } }, push: vi.fn() } }))
vi.mock('@/api/accounts', () => ({ fetchMe: vi.fn(), changePassword: vi.fn() }))

const { changePassword, fetchMe } = await import('@/api/accounts')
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

  it('비밀번호를 바꾸면 새 토큰으로 이어서 쓰고, 실패하면 그대로', async () => {
    const auth = useAuthStore()
    changePassword.mockRejectedValueOnce(new Error('400'))
    await expect(auth.changePassword({})).rejects.toThrow()
    expect(sessionStorage.getItem('moi-token')).toBe('abc')
    changePassword.mockResolvedValueOnce({ data: { key: 'new' } })
    await auth.changePassword({})
    expect(sessionStorage.getItem('moi-token')).toBe('new')
    expect(auth.isLoggedIn).toBe(true)
  })
})
