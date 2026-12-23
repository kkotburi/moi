import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const push = vi.fn()
vi.mock('vue-router', () => ({ useRoute: () => ({ query: {} }), useRouter: () => ({ push }) }))
const auth = { user: null, updateProfile: vi.fn(), withdraw: vi.fn() }
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/api/accounts', () => ({ changePassword: vi.fn(), uploadAvatar: vi.fn(), deleteAvatar: vi.fn() }))

const { uploadAvatar, deleteAvatar } = await import('@/api/accounts')
const { default: ProfileEditView } = await import('@/views/ProfileEditView.vue')
const { default: UserAvatar } = await import('@/components/UserAvatar.vue')

function choose(w, file) {
  const input = w.get('[data-test=avatar-input]')
  Object.defineProperty(input.element, 'files', { value: [file], configurable: true })
  return input.trigger('change')
}

describe('프로필 사진', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    auth.user = { username: 'me', nickname: '나', email: '', bio: '', household_size: 1, avatar: '' }
  })

  it('사진이 있으면 사진, 없으면 사람 실루엣', () => {
    expect(mount(UserAvatar, { props: { user: { nickname: '모이' } } }).find('[data-test=avatar-default]').exists()).toBe(true)
    const w = mount(UserAvatar, { props: { user: { nickname: '모이', avatar: '/media/avatars/a.jpg' } } })
    expect(w.get('[data-test=avatar-photo]').attributes('src')).toBe('/media/avatars/a.jpg')
    expect(w.find('[data-test=avatar-default]').exists()).toBe(false)
  })

  it('고르면 바로 올리고, 지울 수 있음', async () => {
    uploadAvatar.mockResolvedValue({ data: { avatar: 'http://x/media/avatars/new.jpg' } })
    const w = mount(ProfileEditView, { global: { stubs: { PageHeader: true } } })
    expect(w.get('[data-test=avatar-pick]').text()).toBe('사진 올리기')
    await choose(w, new File(['x'], 'a.png', { type: 'image/png' }))
    await flushPromises()
    expect(uploadAvatar).toHaveBeenCalled()
    expect(auth.user.avatar).toBe('http://x/media/avatars/new.jpg')
    expect(push).toHaveBeenCalledWith({ name: 'profile', params: { username: 'me' } }) // 저장하면 내 프로필로
    await w.get('[data-test=avatar-remove]').trigger('click')
    await flushPromises()
    expect(deleteAvatar).toHaveBeenCalled()
    expect(auth.user.avatar).toBe('')
  })

  it('저장하지 않은 프로필 내용이 있으면 이 화면에 남아 알림', async () => {
    uploadAvatar.mockResolvedValue({ data: { avatar: '/new.jpg' } })
    const w = mount(ProfileEditView, { global: { stubs: { PageHeader: true } } })
    await w.get('[data-test=nickname]').setValue('쓰는 중')
    await choose(w, new File(['x'], 'a.png', { type: 'image/png' }))
    await flushPromises()
    expect(push).not.toHaveBeenCalled()
    expect(w.get('[data-test=avatar-message]').text()).toContain('저장하지 않은 내용이 있어')
  })

  it('형식·크기가 맞지 않으면 올리지 않음', async () => {
    const w = mount(ProfileEditView, { global: { stubs: { PageHeader: true } } })
    await choose(w, new File(['x'], 'a.gif', { type: 'image/gif' }))
    expect(w.get('[data-test=avatar-message]').text()).toBe('JPG, PNG, WEBP 사진만 올릴 수 있어요.')
    const big = new File(['x'], 'b.jpg', { type: 'image/jpeg' })
    Object.defineProperty(big, 'size', { value: 6 * 1024 * 1024 })
    await choose(w, big)
    expect(w.get('[data-test=avatar-message]').text()).toBe('사진은 5MB까지 올릴 수 있어요.')
    expect(uploadAvatar).not.toHaveBeenCalled()
  })
})
