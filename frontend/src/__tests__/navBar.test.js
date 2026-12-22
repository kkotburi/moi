import { expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

vi.mock('vue-router', () => ({ useRoute: () => ({ path: '/' }), useRouter: () => ({ push: vi.fn() }) }))
const auth = { isLoggedIn: true, user: { username: 'me', nickname: '나나', avatar: '/media/avatars/me.jpg' } }
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))

const { default: NavBar } = await import('@/components/NavBar.vue')
const render = () => mount(NavBar, { global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })

it('위쪽 메뉴의 내 동그라미도 프로필 사진을 보여 주고, 없으면 사람 실루엣', () => {
  expect(render().get('.user-chip [data-test=avatar-photo]').attributes('src')).toBe('/media/avatars/me.jpg')
  auth.user = { username: 'me', nickname: '나나', avatar: '' }
  expect(render().find('.user-chip [data-test=avatar-default]').exists()).toBe(true)
})

it('휴대폰 메뉴: 열려 있을 때만, 메뉴 바깥을 누르면 닫음', async () => {
  const w = mount(NavBar, { attachTo: document.body, global: { stubs: { RouterLink: { template: '<a><slot /></a>' } } } })
  const clicked = vi.fn()
  w.get('.navbar-toggler').element.addEventListener('click', clicked) // 여닫는 일은 Bootstrap 이 함
  document.body.click()
  expect(clicked).not.toHaveBeenCalled()
  w.get('#nav').element.classList.add('show')
  await w.get('.dropdown-toggle').trigger('click') // 메뉴 안
  expect(clicked).not.toHaveBeenCalled()
  document.body.click()
  expect(clicked).toHaveBeenCalledTimes(1)
  w.unmount()
  document.body.click()
  expect(clicked).toHaveBeenCalledTimes(1)
})
