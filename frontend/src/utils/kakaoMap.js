// 카카오맵 JavaScript SDK 불러오기. 지도를 처음 그릴 때 한 번만 받음
// 키는 공개용(사용 도메인을 카카오 개발자 사이트에서 제한)이고, 없으면 지도 없이 목록만 보여 줌
const TIMEOUT = 8000
let loading = null

export const mapKey = () => import.meta.env.VITE_KAKAO_MAP_KEY || ''

export function loadKakaoMap() {
  loading ||= new Promise((resolve, reject) => {
    const script = document.createElement('script')
    const timer = setTimeout(() => reject(new Error('카카오맵 응답 없음')), TIMEOUT)
    script.src = `https://dapi.kakao.com/v2/maps/sdk.js?appkey=${encodeURIComponent(mapKey())}&autoload=false`
    script.onload = () => {
      if (!window.kakao?.maps) return reject(new Error('카카오맵을 쓸 수 없음'))
      return window.kakao.maps.load(() => { clearTimeout(timer); resolve(window.kakao.maps) })
    }
    script.onerror = () => { clearTimeout(timer); reject(new Error('카카오맵을 받지 못함')) }
    document.head.append(script)
  }).catch((error) => { loading = null; throw error }) // 다음에 다시 시도할 수 있게
  return loading
}
