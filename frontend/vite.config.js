import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// 개발할 때 /api 요청을 Django(8000)로 넘깁니다. (CORS 설정 없이 같은 주소처럼 동작)
export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000',
      '/media': 'http://127.0.0.1:8000', // 프로필 사진
    },
  },
  // npm test (Vitest): 브라우저 없이 화면 부품·도우미 함수를 확인
  test: {
    environment: 'jsdom',
  },
})
