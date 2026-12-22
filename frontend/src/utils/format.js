export const won = (value) => `${Number(value || 0).toLocaleString('ko-KR')}원`

// 어림 금액 (서버 challenges/rules.py 의 rough 와 같은 규칙): 1만 원 미만 100원, 100만 원 미만 1,000원, 그 이상 1만 원 단위
export const rough = (value) => {
  const n = Number(value) || 0
  const size = Math.abs(n)
  const unit = size < 10000 ? 100 : size < 1000000 ? 1000 : 10000
  return Math.sign(n) * Math.floor(size / unit + 0.5) * unit
}

export const percent = (ratio) => `${Math.round((ratio || 0) * 1000) / 10}%`

// 절약액 표시 (계산은 서버 값 그대로): 양수 '10,000원 절약', 음수 '10,000원 증가', 0 '지출 변화 없음'
export const savingText = (amount) => {
  const value = Number(amount) || 0
  if (value > 0) return `${won(value)} 절약`
  if (value < 0) return `${won(-value)} 증가`
  return '지출 변화 없음'
}

// 절약은 초록, 증가는 빨강, 변화 없음은 회색
export const savingClass = (amount) => {
  const value = Number(amount) || 0
  if (value > 0) return 'text-positive'
  if (value < 0) return 'text-negative'
  return 'text-secondary'
}

export const dateTime = (iso) =>
  iso ? new Date(iso).toLocaleString('ko-KR', { dateStyle: 'medium', timeStyle: 'short' }) : ''

// 'YYYY-MM-DD' (로컬 시간 기준)
export const toISODate = (date) => {
  const d = new Date(date)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export const today = () => toISODate(new Date())

export const firstDayOfMonth = () => {
  const d = new Date()
  return toISODate(new Date(d.getFullYear(), d.getMonth(), 1))
}

export const addDays = (iso, days) => {
  const d = new Date(`${iso}T00:00:00`)
  d.setDate(d.getDate() + days)
  return toISODate(d)
}

export const daysBetween = (start, end) =>
  Math.round((new Date(`${end}T00:00:00`) - new Date(`${start}T00:00:00`)) / 86400000) + 1

// '방금 전', '3분 전', '2일 전' (일주일이 넘으면 날짜)
export const relativeTime = (iso) => {
  if (!iso) return ''
  const diff = (Date.now() - new Date(iso).getTime()) / 1000
  if (diff < 60) return '방금 전'
  if (diff < 3600) return `${Math.floor(diff / 60)}분 전`
  if (diff < 86400) return `${Math.floor(diff / 3600)}시간 전`
  if (diff < 604800) return `${Math.floor(diff / 86400)}일 전`
  return new Date(iso).toLocaleDateString('ko-KR')
}

// 기간 진행률 0~1 (시작 전 0, 끝나면 1)
export const periodProgress = (start, end) => {
  const total = daysBetween(start, end)
  const passed = daysBetween(start, today())
  return Math.min(1, Math.max(0, passed / total))
}

// 받침에 맞는 목적격 조사: '외식을', '문화·여가를'
export const withObject = (word = '') => {
  const code = word.charCodeAt(word.length - 1) - 0xac00
  if (code < 0 || code > 11171) return `${word}을(를)`
  return `${word}${code % 28 ? '을' : '를'}`
}
