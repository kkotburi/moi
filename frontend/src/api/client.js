import axios from 'axios'
import router from '@/router'
import { useAuthStore } from '@/stores/auth'

export const TOKEN_KEY = 'moi-token'

const client = axios.create({
  baseURL: import.meta.env.VITE_API_BASE || '/api/v1',
})

// 로그인 토큰 자동 첨부
client.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) config.headers.Authorization = `Token ${token}`
  return config
})

// 401 이면 토큰을 지우고, 로그인이 필요한 화면에 있을 때만 로그인 화면으로
// (만료된 토큰이 남아 있어도 공개 화면은 그대로 볼 수 있게)
client.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      useAuthStore().clear()
      const route = router.currentRoute.value
      if (route.meta.requiresAuth) {
        router.push({ name: 'login', query: { next: route.fullPath } })
      }
    }
    return Promise.reject(error)
  },
)

export default client
