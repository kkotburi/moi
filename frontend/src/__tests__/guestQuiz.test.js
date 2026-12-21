import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'

const push = vi.fn()
const route = { query: {} }
vi.mock('vue-router', () => ({ useRouter: () => ({ push }), useRoute: () => route }))
const auth = { isLoggedIn: false, loadMe: vi.fn(), signup: vi.fn(), login: vi.fn() }
vi.mock('@/stores/auth', () => ({ useAuthStore: () => auth }))
vi.mock('@/api/surveys', () => ({ fetchQuestions: vi.fn(), previewQuiz: vi.fn(), submitQuiz: vi.fn() }))
// 가입 화면이 쓰는 계정 API (중복 확인 등)는 이 테스트와 상관없어 비워 둠
vi.mock('@/api/accounts', () => ({ checkAvailability: vi.fn().mockResolvedValue({ data: {} }) }))

const { fetchQuestions, previewQuiz, submitQuiz } = await import('@/api/surveys')
const { default: MbtiQuizView } = await import('@/views/MbtiQuizView.vue')
const { default: SignupView } = await import('@/views/SignupView.vue')
const { default: LoginView } = await import('@/views/LoginView.vue')

const stubs = { RouterLink: RouterLinkStub, TypeCharacter: true, PageHeader: true }
const TYPE = { code: 'PVX', name: '가성비 탐험가', summary: '한 줄 요약', description: '강점: 꼼꼼함 / 비교' }

// 필수 칸을 모두 채우고 보냄 (로그인·가입 공통)
async function fillAndSubmit(w) {
  for (const input of w.findAll('input[required]')) await input.setValue('test-value-1')
  await w.get('form').trigger('submit')
}

describe('로그인 전 간이 검사', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    sessionStorage.clear()
    auth.isLoggedIn = false
    route.query = {}
    fetchQuestions.mockResolvedValue({ data: { axes: [], questions: [{ id: 7, content: '질문' }] } })
    previewQuiz.mockResolvedValue({ data: { spending_type: TYPE, axis_scores: {} } })
    submitQuiz.mockResolvedValue({ data: {} })
  })

  it('결과만 계산해 보여 주고 답은 가입할 때까지 맡아 둠', async () => {
    const w = mount(MbtiQuizView, { global: { stubs } })
    await flushPromises()
    expect(w.find('[data-test=guest-note]').exists()).toBe(true)
    await w.get('.btn-moi').trigger('click') // 검사 시작
    await w.findAll('.choice')[3].trigger('click')
    await w.get('.btn-moi').trigger('click') // 결과 보기
    await flushPromises()
    expect(previewQuiz).toHaveBeenCalledWith({ 7: 4 })
    expect(submitQuiz).not.toHaveBeenCalled()
    expect(w.get('[data-test=guest-result]').text()).toContain('가성비 탐험가')
    expect(JSON.parse(sessionStorage.getItem('moi-pending-quiz'))).toEqual({ 7: 4 })
    expect(w.getComponent('[data-test=guest-login]').props('to')).toEqual({ name: 'login', query: { quiz: 'save', next: '/mbti' } })
  })

  it('가입하면 맡아 둔 결과를 저장하고 홈으로, 없으면 간이 검사로', async () => {
    sessionStorage.setItem('moi-pending-quiz', JSON.stringify({ 7: 4 }))
    const w = mount(SignupView, { global: { stubs } })
    await fillAndSubmit(w)
    await flushPromises()
    expect(submitQuiz).toHaveBeenCalledWith({ 7: 4 })
    expect(push).toHaveBeenLastCalledWith('/')
    expect(sessionStorage.getItem('moi-pending-quiz')).toBeNull()

    await fillAndSubmit(w)
    await flushPromises()
    expect(submitQuiz).toHaveBeenCalledTimes(1)
    expect(push).toHaveBeenLastCalledWith('/mbti/quiz')
  })

  it('로그인 화면에서 가입으로 넘어가도 보던 화면으로 돌아감, 앱 밖 주소는 쓰지 않음', async () => {
    route.query = { next: '/challenges/7' }
    const login = mount(LoginView, { global: { stubs } })
    expect(login.getComponent('[data-test=to-signup]').props('to')).toEqual({ name: 'signup', query: { next: '/challenges/7' } })
    const signup = mount(SignupView, { global: { stubs } })
    await fillAndSubmit(signup)
    await flushPromises()
    expect(push).toHaveBeenLastCalledWith('/challenges/7')

    for (const next of ['//evil.example', '/\\evil.example', 'https://evil.example']) {
      route.query = { next }
      const w = mount(LoginView, { global: { stubs } })
      await fillAndSubmit(w)
      await flushPromises()
      expect(push).toHaveBeenLastCalledWith('/')
    }
  })

  it('아이디나 비밀번호가 틀리면 쉬운 말로 알림', async () => {
    auth.login.mockRejectedValueOnce({ response: { status: 400, data: { non_field_errors: ['주어진 자격 증명으로 로그인이 불가능합니다.'] } } })
    const w = mount(LoginView, { global: { stubs } })
    await fillAndSubmit(w)
    await flushPromises()
    expect(w.get('[data-test=form-alert]').text()).toBe('아이디나 비밀번호가 맞지 않아요.')
  })

  it('로그인은 결과 화면에서 왔을 때만 저장', async () => {
    sessionStorage.setItem('moi-pending-quiz', JSON.stringify({ 7: 4 }))
    const plain = mount(LoginView, { global: { stubs } })
    await fillAndSubmit(plain)
    await flushPromises()
    expect(submitQuiz).not.toHaveBeenCalled()

    route.query = { quiz: 'save', next: '/mbti' }
    const w = mount(LoginView, { global: { stubs } })
    expect(w.find('[data-test=quiz-save-note]').exists()).toBe(true)
    await fillAndSubmit(w)
    await flushPromises()
    expect(submitQuiz).toHaveBeenCalledWith({ 7: 4 })
    expect(push).toHaveBeenLastCalledWith('/mbti')
  })
})
