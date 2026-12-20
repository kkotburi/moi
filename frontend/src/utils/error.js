// 서버(DRF)의 기본 문구 중 사용자가 알아듣기 어려운 것만 쉬운 말로
const PLAIN = {
  '이 필드는 blank일 수 없습니다.': '빈칸을 채워 주세요.',
  '이 필드는 null일 수 없습니다.': '빈칸을 채워 주세요.',
  '이 필드는 필수 항목입니다.': '빠진 칸을 채워 주세요.',
}

// DRF 오류 응답을 화면에 보여줄 한 줄 문장으로 바꿉니다.
export function errorMessage(error, fallback = '요청을 처리하지 못했어요.') {
  if (error?.isAxiosError && !error.response) return '서버에 연결하지 못했어요. 잠시 뒤 다시 시도해 주세요.'
  const data = error?.response?.data
  if (!data) return fallback
  if (typeof data === 'string') return fallback
  if (data.detail) return data.detail
  const messages = []
  for (const value of Object.values(data)) {
    if (Array.isArray(value)) messages.push(...value.filter((v) => typeof v === 'string'))
    else if (typeof value === 'string') messages.push(value)
  }
  return [...new Set(messages.map((m) => PLAIN[m] || m))].join(' ') || fallback
}
