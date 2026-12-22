import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const push = vi.fn()
vi.mock('vue-router', () => ({ useRouter: () => ({ push }), useRoute: () => ({ query: {} }) }))
const auth = { signup: vi.fn() }
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/api/accounts', () => ({ checkAvailability: vi.fn() }))
// 가입 뒤 검사 결과 저장 등 설문 API는 이 테스트와 상관없어 비워 둠
vi.mock('@/api/surveys', () => ({ submitQuiz: vi.fn() }))

const { checkAvailability } = await import('@/api/accounts')
const { default: SignupView } = await import('@/views/SignupView.vue')

describe('회원가입: 아이디·닉네임 중복 미리 확인', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    checkAvailability.mockImplementation(async (params) => {
      const [key, value] = Object.entries(params)[0]
      const taken = value === 'demo' || value === '모이데모'
      return { data: { [key]: { available: !taken, message: taken ? '이미 사용 중이에요.' : '사용할 수 있어요.' } } }
    })
  })

  it('칸을 벗어나면 확인해서 결과를 보여 주고, 값을 고치면 결과를 지움', async () => {
    const w = mount(SignupView)
    await w.get('[data-test=username]').setValue('demo')
    await w.get('[data-test=username]').trigger('blur')
    await flushPromises()
    expect(checkAvailability).toHaveBeenCalledWith({ username: 'demo' })
    expect(w.get('[data-test=username-check]').text()).toBe('이미 사용 중이에요.')
    expect(w.get('[data-test=username]').classes()).toContain('is-invalid')
    await w.get('[data-test=username]').setValue('new_one')
    expect(w.find('[data-test=username-check]').exists()).toBe(false)
    await w.get('[data-test=username]').trigger('blur')
    await flushPromises()
    expect(w.get('[data-test=username]').classes()).toContain('is-valid')
  })

  it('아이디에 한글을 쓰면 바로 알리고, 서버에 묻거나 가입 요청을 보내지 않음', async () => {
    const w = mount(SignupView)
    for (const [key, value] of Object.entries({ username: 'moi한글', nickname: '새닉', password1: 'test-pass-1', password2: 'test-pass-1' })) {
      await w.get(`[data-test=${key}]`).setValue(value)
    }
    expect(w.get('[data-test=username-check]').text()).toContain('영문, 숫자')
    expect(w.get('[data-test=username]').classes()).toContain('is-invalid')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(checkAvailability).not.toHaveBeenCalledWith({ username: 'moi한글' })
    expect(auth.signup).not.toHaveBeenCalled()
    await w.get('[data-test=username]').setValue('Gumi0201')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(auth.signup).toHaveBeenCalled()
  })

  it('사용 중인 닉네임이면 가입 요청을 보내지 않음', async () => {
    const w = mount(SignupView)
    await w.get('[data-test=username]').setValue('new_one')
    await w.get('[data-test=nickname]').setValue('모이데모')
    await w.get('[data-test=password1]').setValue('test-pass-1')
    await w.get('[data-test=password2]').setValue('test-pass-1')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(auth.signup).not.toHaveBeenCalled()
    expect(w.text()).toContain('이미 사용 중이에요.')
    await w.get('[data-test=nickname]').setValue('새닉네임')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(auth.signup).toHaveBeenCalled()
    expect(push).toHaveBeenCalledWith('/mbti/quiz')
  })

  it('빈칸이 있으면 브라우저 말풍선 대신 칸마다 아래에 알리고 보내지 않음', async () => {
    const w = mount(SignupView)
    expect(w.get('form').attributes('novalidate')).toBeDefined()
    await w.get('[data-test=email]').setValue('이메일아님')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(auth.signup).not.toHaveBeenCalled()
    expect(w.findAll('.invalid-feedback').map((e) => e.text())).toEqual([
      '아이디를 입력해 주세요.', '닉네임을 입력해 주세요.', '이메일 형식을 확인해 주세요. (예: moi@example.com)',
      '비밀번호를 입력해 주세요.', '비밀번호 확인을 입력해 주세요.',
    ])
  })
})
