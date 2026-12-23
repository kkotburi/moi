import { ref } from 'vue'
import { errorMessage } from '@/utils/error'

// 화면 데이터 불러오기 상태 (불러오는 중 / 실패 메시지)
// const { loading, error, run } = useLoader()
// fallback 에 함수를 넘기면 그 함수가 오류를 문장으로 바꿈. missing: 서버가 없다고 답했는지(404)
// const res = await run(() => fetchX(params))  → 실패했거나 더 새 요청이 있으면 undefined
export function useLoader(fallback = '정보를 불러오지 못했어요.') {
  const loading = ref(false)
  const error = ref('')
  const missing = ref(false)
  let latest = 0

  async function run(request) {
    const mine = ++latest
    loading.value = true
    error.value = ''
    missing.value = false
    try {
      const result = await request()
      return mine === latest ? result : undefined // 필터를 빠르게 바꿀 때 늦게 온 옛 응답은 버림
    } catch (e) {
      if (mine === latest) {
        error.value = typeof fallback === 'function' ? fallback(e) : errorMessage(e, fallback)
        missing.value = e?.response?.status === 404
      }
      return undefined
    } finally {
      if (mine === latest) loading.value = false
    }
  }

  return { loading, error, missing, run }
}
