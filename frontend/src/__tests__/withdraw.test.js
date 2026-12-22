import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const push = vi.fn()
vi.mock('vue-router', () => ({ useRoute: () => ({ query: {} }), useRouter: () => ({ push }) }))
const auth = { user: { username: 'me', nickname: '나', email: '', bio: '', household_size: 1, avatar: '' }, withdraw: vi.fn() }
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/utils/dialog', () => ({ askConfirm: vi.fn(), showAlert: vi.fn() }))
vi.mock('@/api/accounts', () => ({ changePassword: vi.fn(), checkPassword: vi.fn(), uploadAvatar: vi.fn(), deleteAvatar: vi.fn() }))

const dialog = await import('@/utils/dialog')
const { checkPassword } = await import('@/api/accounts')
const { default: ProfileEditView } = await import('@/views/ProfileEditView.vue')

describe('회원탈퇴: 비밀번호가 맞아야 버튼이 켜짐 (12/19 유저테스트 프로필 9)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    dialog.askConfirm.mockResolvedValue(true)
  })

  async function enter(w, value) {
    await w.get('[data-test=withdraw-password]').setValue(value)
    await w.get('[data-test=withdraw-password]').element.form.dispatchEvent(new Event('submit', { cancelable: true }))
    await flushPromises()
  }
  const off = (w) => w.get('[data-test=withdraw]').attributes('disabled') !== undefined

  it('틀리면 알리고 꺼진 채, 맞으면 켜지고, 비밀번호를 고치면 다시 꺼짐', async () => {
    const w = mount(ProfileEditView, { global: { stubs: { PageHeader: true } } })
    expect(off(w)).toBe(true)
    checkPassword.mockRejectedValueOnce({ response: { data: { password: ['비밀번호가 맞지 않아요.'] } } })
    await enter(w, 'wrong')
    expect(off(w)).toBe(true)
    expect(w.text()).toContain('비밀번호가 맞지 않아요.')

    checkPassword.mockResolvedValue({})
    await enter(w, 'right-pass')
    expect(off(w)).toBe(false)
    expect(auth.withdraw).not.toHaveBeenCalled() // 확인만으로는 탈퇴하지 않음

    await w.get('[data-test=withdraw-password]').setValue('right-pass2')
    expect(off(w)).toBe(true)
  })

  it('확인한 뒤 버튼을 누르면 한 번 더 묻고 탈퇴', async () => {
    checkPassword.mockResolvedValue({})
    const w = mount(ProfileEditView, { global: { stubs: { PageHeader: true } } })
    await enter(w, 'right-pass')
    await w.get('[data-test=withdraw]').trigger('click')
    await flushPromises()
    expect(dialog.askConfirm).toHaveBeenCalled()
    expect(auth.withdraw).toHaveBeenCalledWith('right-pass')
    expect(push).toHaveBeenCalledWith('/')
  })
})
