import { expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

vi.mock('vue-router', () => ({ useRoute: () => ({ path: '/' }), useRouter: () => ({ push: vi.fn() }) }))
const auth = { isLoggedIn: true, user: { username: 'me', nickname: '나나', avatar: '/media/avatars/me.jpg' } }
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))

const { default: NavBar } = await import('@/components/NavBar.vue')
const render = () => mount(NavBar, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })

it('위쪽 메뉴의 내 동그라미도 프로필 사진을 보여 주고, 없으면 첫 글자', () => {
  expect(render().get('.user-chip [data-test=avatar-photo]').attributes('src')).toBe('/media/avatars/me.jpg')
  auth.user = { username: 'me', nickname: '나나', avatar: '' }
  expect(render().get('.user-chip .user-avatar').text()).toBe('나')
})
