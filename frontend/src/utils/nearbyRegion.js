// 주변 절약 판매처에서 마지막으로 고른 지역 (이 브라우저에만 저장. 현재 위치는 저장하지 않음)
const KEY = 'moi-nearby-region'
const text = (value) => (typeof value === 'string' ? value : '')

export function savedRegion() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY))
    return { sido: text(saved?.sido), sigungu: text(saved?.sigungu) }
  } catch { return { sido: '', sigungu: '' } } // 저장값이 깨졌으면 새로 고르게 함
}

export const saveRegion = (region) => localStorage.setItem(KEY, JSON.stringify(region))
