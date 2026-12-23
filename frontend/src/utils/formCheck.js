// 입력 검사를 브라우저 기본 말풍선 대신 화면 안 알림으로 보여 줌 (12/19 유저테스트 프로필 7).
// 양식에는 novalidate 를 넣고, 칸에는 지금처럼 required·min·max 등과 알림에 쓸 이름(data-label)을 적습니다.
import { withObject } from '@/utils/format'

const withTopic = (word) => {
  const code = word.charCodeAt(word.length - 1) - 0xac00
  if (code < 0 || code > 11171) return `${word}은(는)`
  return `${word}${code % 28 ? '은' : '는'}`
}

function problemText(el) {
  const label = el.dataset.label || '빈칸'
  const v = el.validity
  const isDate = el.type === 'date'
  const number = (n) => (isDate ? n : Number(n).toLocaleString('ko-KR'))
  if (v.customError) return el.validationMessage // 칸에서 직접 확인한 문제 (예: 쉼표가 들어간 금액)
  if (v.badInput) return `${withObject(label)} ${isDate ? '끝까지 골라' : '숫자로 입력해'} 주세요.`
  if (v.valueMissing) return `${withObject(label)} ${isDate || el.tagName === 'SELECT' ? '골라' : '입력해'} 주세요.`
  if (v.typeMismatch && el.type === 'email') return '이메일 형식을 확인해 주세요. (예: moi@example.com)'
  if (v.rangeUnderflow) return isDate ? `${withTopic(label)} ${el.min}부터 고를 수 있어요.` : `${withTopic(label)} ${number(el.min)} 이상으로 입력해 주세요.`
  if (v.rangeOverflow) return isDate ? `${withTopic(label)} ${el.max}까지 고를 수 있어요.` : `${withTopic(label)} ${number(el.max)} 이하로 입력해 주세요.`
  if (v.stepMismatch) return Number(el.step) > 1 ? `${withTopic(label)} ${number(el.step)} 단위로 입력해 주세요.` : `${withTopic(label)} 소수점 없이 입력해 주세요.`
  return `${withObject(label)} 확인해 주세요.`
}

const inView = (el) => {
  const box = el.getBoundingClientRect()
  return box.top >= 0 && box.bottom <= window.innerHeight
}

// 잘못된 칸을 모두 [{ name, message }] 로. 그 칸은 맞게 고칠 때까지 빨간 테두리(aria-invalid, style.css)
export function formProblems(form) {
  const wrong = [...form.elements].filter((el) => el.willValidate && !el.validity.valid)
  for (const el of wrong) {
    el.setAttribute('aria-invalid', 'true')
    el.addEventListener('input', () => el.removeAttribute('aria-invalid'), { once: true })
  }
  // 화면에 보이는 칸이면 바로 고칠 수 있게 커서를 둠 (긴 양식에서 화면이 튀어 알림이 안 보이게 되지 않도록)
  if (wrong[0] && inView(wrong[0])) wrong[0].focus()
  return wrong.map((el) => ({ name: el.name, message: problemText(el) }))
}

// 첫 번째 문제만 한 문장으로 (없으면 '')
export const formProblem = (form) => formProblems(form)[0]?.message || ''
