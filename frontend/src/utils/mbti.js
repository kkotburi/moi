// 소비 MBTI 유형 설명 다루기

// 그림이 있는 유형 코드 (public/characters/코드.webp)
export const CHARACTER_CODES = ['PVX', 'PVO', 'PEX', 'PEO', 'IVX', 'IVO', 'IEX', 'IEO']

export const characterUrl = (code) =>
  CHARACTER_CODES.includes(code) ? `${import.meta.env.BASE_URL}characters/${code}.webp` : ''

// "강점: a / b\n주의할 점: c / d\n추천 챌린지: e / f" → [{ label, items }]
export function parseTypeDescription(text) {
  return String(text || '')
    .split('\n')
    .map((line) => {
      const at = line.indexOf(':')
      if (at < 0) return null
      const items = line.slice(at + 1).split('/').map((s) => s.trim()).filter(Boolean)
      return items.length ? { label: line.slice(0, at).trim(), items } : null
    })
    .filter(Boolean)
}
