import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import * as api from '@/api/accounts'
import { TOKEN_KEY } from '@/api/client'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem(TOKEN_KEY))
  const user = ref(null)
  const isLoggedIn = computed(() => !!token.value)

  function setToken(key) {
    // 계정이 바뀌면 AI 코치 대화(가계부 내용이 들어 있음)를 남기지 않음
    if (key !== token.value) sessionStorage.removeItem('moi-coach')
    token.value = key
    if (key) localStorage.setItem(TOKEN_KEY, key)
    else localStorage.removeItem(TOKEN_KEY)
  }

  function clear() {
    setToken(null)
    user.value = null
  }

  async function loadMe() {
    if (!token.value) return null
    try {
      const { data } = await api.fetchMe()
      user.value = data
    } catch (e) {
      // 토큰이 만료·삭제된 경우(401)만 로그아웃. 서버가 잠깐 꺼졌을 때는 로그인을 유지
      if (e?.response?.status === 401) {
        setToken(null)
        user.value = null
      }
    }
    return user.value
  }

  async function login(credentials) {
    const { data } = await api.login(credentials)
    setToken(data.key)
    await loadMe()
  }

  async function signup(form) {
    const { data } = await api.signup(form)
    setToken(data.key)
    await loadMe()
  }

  async function logout() {
    try {
      await api.logout()
    } finally {
      setToken(null)
      user.value = null
    }
  }

  async function withdraw(password) {
    await api.withdraw(password)
    setToken(null)
    user.value = null
  }

  async function updateProfile(form) {
    const { data } = await api.updateMe(form)
    user.value = data
  }

  return { token, user, isLoggedIn, clear, loadMe, login, signup, logout, withdraw, updateProfile }
})
