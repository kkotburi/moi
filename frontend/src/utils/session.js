// 로그인 상태 보관: 탭마다 따로(sessionStorage) 두어서 탭을 닫으면 로그아웃되고, 새 탭에서는 다시 로그인함.
// 30분 동안 쓰지 않으면 로그아웃 (서버 토큰도 따로 만료됨: backend/accounts/tokens.py)
export const TOKEN_KEY = 'moi-token'
const ACTIVE_KEY = 'moi-last-active'
const TAB_KEY = 'moi-tab'

export const IDLE_MS = 30 * 60 * 1000
const PING_MS = 4 * 60 * 1000 // 요청 없이 글만 쓰고 있어도 서버 토큰이 만료되지 않게 알리는 간격
const CHECK_MS = 15 * 1000
const CLAIM_WAIT_MS = 500

export const readToken = () => sessionStorage.getItem(TOKEN_KEY)

export function writeToken(key) {
  if (key) {
    sessionStorage.setItem(TOKEN_KEY, key)
    markActive()
    if (!held) { // 이 탭의 이름표를 아직 쥐고 있지 않으면 새로 만듦 (복제하면서 따라온 이름표는 쓰지 않음)
      sessionStorage.setItem(TAB_KEY, `${Date.now()}-${Math.random().toString(36).slice(2)}`)
      holdTab()
    }
  } else {
    sessionStorage.removeItem(TOKEN_KEY)
    sessionStorage.removeItem(ACTIVE_KEY)
  }
}

const markActive = () => sessionStorage.setItem(ACTIVE_KEY, String(Date.now()))
export const isIdle = () => Date.now() - Number(sessionStorage.getItem(ACTIVE_KEY) || 0) >= IDLE_MS

// 탭을 복제하면 브라우저가 sessionStorage 도 복사함. 탭마다 이름표를 두고 그 이름의 잠금(Web Locks)을 쥐고 있어서,
// 같은 이름표를 다른 탭이 이미 쥐고 있으면 복제된 탭으로 봄. (잠금을 못 쓰는 환경이면 확인하지 않음)
let held = ''
function holdTab() {
  const name = sessionStorage.getItem(TAB_KEY)
  if (!name || held === name || !navigator.locks) return Promise.resolve(true)
  return new Promise((resolve) => {
    // 새로고침 직후에는 앞 화면이 잠금을 놓을 때까지 잠깐 기다림
    const stop = new AbortController()
    const timer = setTimeout(() => stop.abort(), CLAIM_WAIT_MS)
    navigator.locks.request(`moi-tab-${name}`, { signal: stop.signal }, () => {
      clearTimeout(timer)
      held = name
      resolve(true)
      return new Promise(() => {}) // 탭이 닫힐 때까지 쥐고 있음
    }).catch((e) => resolve(e?.name !== 'AbortError')) // 기다려도 못 얻으면 복제된 탭
  })
}

// 앱을 띄우기 전에 한 번: 이 탭에 남은 로그인을 그대로 써도 되는지 확인
export async function restoreSession() {
  localStorage.removeItem(TOKEN_KEY) // 예전 버전이 남긴 로그인 (모든 탭이 같이 쓰던 것)
  if (!readToken()) return
  const mine = await holdTab()
  if (mine && !isIdle()) return markActive()
  writeToken(null)
}

const EVENTS = ['pointerdown', 'pointermove', 'keydown', 'wheel', 'scroll', 'touchstart']

// 쓰고 있는지 지켜봄. onIdle: 30분 동안 쓰지 않았을 때, onPing: 쓰고 있는 동안 가끔 → 멈추는 함수를 돌려줌
export function watchIdle({ onIdle, onPing }) {
  let marked = 0
  let pinged = Date.now()
  const check = () => {
    if (!readToken() || !isIdle()) return false
    onIdle()
    return true
  }
  const onActivity = () => {
    const now = Date.now()
    if (now - marked < 1000 || !readToken()) return
    marked = now
    if (check()) return // 컴퓨터가 잠들었다 깨면 타이머보다 움직임이 먼저 올 수 있음
    markActive()
    if (now - pinged >= PING_MS) {
      pinged = now
      onPing()
    }
  }
  const timer = setInterval(check, CHECK_MS)
  for (const name of EVENTS) window.addEventListener(name, onActivity, { passive: true, capture: true })
  document.addEventListener('visibilitychange', check)
  return () => {
    clearInterval(timer)
    for (const name of EVENTS) window.removeEventListener(name, onActivity, { capture: true })
    document.removeEventListener('visibilitychange', check)
  }
}
