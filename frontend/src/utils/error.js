import { withObject } from '@/utils/format'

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

// 화면 하나를 채우는 정보(챌린지·글·사용자·상품)를 못 불러왔을 때, 왜 그런지 알려 주는 문장. name: '챌린지'
export function loadErrorMessage(error, name) {
  const what = withObject(name)
  const status = error?.response?.status
  if (status === 404) return `${what} 찾을 수 없어요.`
  if (status === 401) return '로그인이 끝났어요. 다시 로그인하거나, 다시 시도를 눌러 로그인 없이 볼 수 있어요.'
  if (error?.isAxiosError && !error.response && !navigator.onLine) return '인터넷 연결이 끊겼어요. 연결을 확인하고 다시 시도해 주세요.'
  if ([502, 503, 504].includes(status)) return '서버가 잠시 응답하지 않아요. 조금 뒤 다시 시도해 주세요.'
  if (status >= 500) return `서버에 문제가 생겨 ${what} 불러오지 못했어요. 잠시 뒤 다시 시도해 주세요.`
  return errorMessage(error, `${what} 불러오지 못했어요.`)
}
