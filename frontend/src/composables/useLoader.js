import { ref } from 'vue'
import { errorMessage } from '@/utils/error'

// 화면 데이터 불러오기 상태 (불러오는 중 / 실패 메시지)
// const { loading, error, run } = useLoader()
// const res = await run(() => fetchX(params))  → 실패했거나 더 새 요청이 있으면 undefined
export function useLoader(fallback = '정보를 불러오지 못했어요.') {
  const loading = ref(false)
  const error = ref('')
  let latest = 0

  async function run(request) {
    const mine = ++latest
    loading.value = true
    error.value = ''
    try {
      const result = await request()
      return mine === latest ? result : undefined // 필터를 빠르게 바꿀 때 늦게 온 옛 응답은 버림
    } catch (e) {
      if (mine === latest) error.value = errorMessage(e, fallback)
      return undefined
    } finally {
      if (mine === latest) loading.value = false
    }
  }

  return { loading, error, run }
}
