import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const push = vi.fn()
vi.mock('vue-router', () => ({ useRoute: () => ({ query: {} }), useRouter: () => ({ push }) }))
const changePassword = vi.fn()
const auth = { user: null, updateProfile: vi.fn(), changePassword }
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/api/accounts', () => ({
  checkAvailability: vi.fn(), checkPassword: vi.fn(), uploadAvatar: vi.fn(), deleteAvatar: vi.fn(),
}))

const { checkAvailability } = await import('@/api/accounts')
const { default: ProfileEditView } = await import('@/views/ProfileEditView.vue')

const render = () => mount(ProfileEditView, { global: { stubs: { PageHeader: true } } })
const errorOf = (w, key) => w.get(`[data-test=${key}-error]`).text()
async function type(w, key, value) {
  await w.get(`[data-test=${key}]`).setValue(value)
  await w.get(`[data-test=${key}]`).trigger('blur')
  await flushPromises()
}

describe('설정: 저장을 누르지 않아도 칸 바로 아래에 알림', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    auth.user = { username: 'me', nickname: '나', email: '', bio: '', household_size: 1, avatar: '' }
    checkAvailability.mockResolvedValue({ data: { nickname: { available: true, message: '' } } })
  })

  it('칸을 벗어나면 알리고, 맞게 고치면 바로 사라짐', async () => {
    const w = render()
    expect(errorOf(w, 'email')).toBe('')
    await type(w, 'email', '이메일아님')
    expect(errorOf(w, 'email')).toContain('이메일 형식')
    expect(w.get('[data-test=email]').classes()).toContain('is-invalid')
    await w.get('[data-test=email]').setValue('a@b.co')
    expect(errorOf(w, 'email')).toBe('')
    await type(w, 'nickname', ' ')
    expect(errorOf(w, 'nickname')).toBe('닉네임을 입력해 주세요.')
  })

  it('이미 쓰는 닉네임도 칸을 벗어나면 알림', async () => {
    checkAvailability.mockResolvedValue({ data: { nickname: { available: false, message: '이미 사용 중인 닉네임이에요.' } } })
    const w = render()
    await type(w, 'nickname', '모이데모')
    expect(errorOf(w, 'nickname')).toBe('이미 사용 중인 닉네임이에요.')
  })

  it('비밀번호: 칸마다 알리고, 비워 두고 지나가기만 하면 알리지 않음', async () => {
    const w = render()
    await w.get('[data-test=old_password]').trigger('blur')
    expect(errorOf(w, 'old_password')).toBe('')
    await type(w, 'old_password', 'old-pass-1')
    await type(w, 'new_password1', 'short')
    expect(errorOf(w, 'new_password1')).toContain('8자 이상')
    await type(w, 'new_password1', 'new-pass-1')
    await type(w, 'new_password2', 'new-pass-2')
    expect(errorOf(w, 'new_password2')).toBe('새 비밀번호와 확인이 달라요.')
    await w.findAll('form')[1].trigger('submit')
    expect(changePassword).not.toHaveBeenCalled()
  })

  it('서버가 틀렸다고 한 칸 아래에 알리고, 바꾸면 내 프로필로 감', async () => {
    const w = render()
    await type(w, 'old_password', 'wrong-pass')
    await type(w, 'new_password1', 'new-pass-1')
    await type(w, 'new_password2', 'new-pass-1')
    changePassword.mockRejectedValueOnce({ response: { status: 400, data: { old_password: ['현재 비밀번호가 맞지 않아요.'] } } })
    await w.findAll('form')[1].trigger('submit')
    await flushPromises()
    expect(errorOf(w, 'old_password')).toBe('현재 비밀번호가 맞지 않아요.')
    expect(push).not.toHaveBeenCalled()
    changePassword.mockResolvedValueOnce({})
    await type(w, 'old_password', 'right-pass')
    await w.findAll('form')[1].trigger('submit')
    await flushPromises()
    expect(push).toHaveBeenCalledWith({ name: 'profile', params: { username: 'me' } })
  })
})
