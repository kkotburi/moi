import { describe, expect, it } from 'vitest'
import { formProblem, formProblems } from '@/utils/formCheck'

function form(html) {
  document.body.innerHTML = `<form novalidate>${html}</form>`
  return document.querySelector('form')
}

describe('입력 검사 알림 문구', () => {
  it('문제가 없으면 빈 문자열, 잠긴 칸은 검사하지 않음', () => {
    expect(formProblem(form('<input required value="점심" data-label="내용"><input required disabled data-label="금액"><button>저장</button>'))).toBe('')
  })

  it('빈칸은 입력, 고르는 칸은 선택으로 안내 (을/를)', () => {
    expect(formProblem(form('<input required data-label="제목">'))).toBe('제목을 입력해 주세요.')
    expect(formProblem(form('<select required data-label="카테고리"><option value="">고르기</option></select>'))).toBe('카테고리를 골라 주세요.')
    expect(formProblem(form('<input type="date" required data-label="시작일">'))).toBe('시작일을 골라 주세요.')
  })

  it('범위와 단위를 숫자로 알려 줌 (은/는)', () => {
    const amount = (value) => form(`<input type="number" min="100" max="100000000" step="100" value="${value}" data-label="목표 금액">`)
    expect(formProblem(amount(0))).toBe('목표 금액은 100 이상으로 입력해 주세요.')
    expect(formProblem(amount(100000100))).toBe('목표 금액은 100,000,000 이하로 입력해 주세요.')
    expect(formProblem(amount(150))).toBe('목표 금액은 100 단위로 입력해 주세요.')
    expect(formProblem(form('<input type="number" min="0" step="1" value="1.5" data-label="목표 횟수">'))).toBe('목표 횟수는 소수점 없이 입력해 주세요.')
    expect(formProblem(form('<input type="date" min="2026-12-20" value="2026-12-01" data-label="시작일">'))).toBe('시작일은 2026-12-20부터 고를 수 있어요.')
  })

  it('잘못된 칸을 모두 표시하고, 고치기 시작하면 표시를 지움', () => {
    const f = form('<input name="a" required data-label="아이디"><input name="b" required data-label="비밀번호">')
    expect(formProblems(f).map((p) => p.name)).toEqual(['a', 'b'])
    const [a, b] = f.querySelectorAll('input')
    expect([a, b].map((el) => el.getAttribute('aria-invalid'))).toEqual(['true', 'true'])
    a.dispatchEvent(new Event('input'))
    expect(a.hasAttribute('aria-invalid')).toBe(false)
    expect(b.hasAttribute('aria-invalid')).toBe(true)
  })
})
