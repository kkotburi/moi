import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import * as api from '@/api/accounts'
import { readToken, writeToken } from '@/utils/session'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(readToken())
  const user = ref(null)
  const isLoggedIn = computed(() => !!token.value)

  function setToken(key) {
    token.value = key
    writeToken(key)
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

  // 비밀번호를 바꾸면 서버가 예전 토큰을 지우고(다른 기기는 로그아웃) 새 토큰을 줌 → 이 탭은 이어서 씀
  async function changePassword(form) {
    const { data } = await api.changePassword(form)
    setToken(data.key)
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

  return { token, user, isLoggedIn, clear, loadMe, login, signup, logout, changePassword, withdraw, updateProfile }
})
