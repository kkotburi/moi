import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { IDLE_MS, readToken, restoreSession, watchIdle, writeToken } from '@/utils/session'

const MIN = 60 * 1000

describe('로그인 보관', () => {
  beforeEach(() => {
    sessionStorage.clear()
    localStorage.clear()
  })

  it('탭에만 저장하고, 예전에 모든 탭이 같이 쓰던 로그인은 지움', async () => {
    localStorage.setItem('moi-token', 'old')
    await restoreSession()
    expect(readToken()).toBeNull()
    expect(localStorage.getItem('moi-token')).toBeNull()
    writeToken('new')
    expect(readToken()).toBe('new')
    expect(localStorage.getItem('moi-token')).toBeNull()
  })

  it('새로고침하면 그대로, 30분 넘게 지난 뒤 열면 로그아웃', async () => {
    writeToken('abc')
    await restoreSession()
    expect(readToken()).toBe('abc')
    sessionStorage.setItem('moi-last-active', String(Date.now() - IDLE_MS))
    await restoreSession()
    expect(readToken()).toBeNull()
  })

  it('다른 탭이 쥔 이름표를 복사해 온 탭(탭 복제)은 로그아웃', async () => {
    sessionStorage.setItem('moi-token', 'abc')
    sessionStorage.setItem('moi-last-active', String(Date.now()))
    sessionStorage.setItem('moi-tab', 'copied')
    const request = vi.fn((_name, { signal }) => new Promise((_, reject) => {
      signal.addEventListener('abort', () => reject(new DOMException('x', 'AbortError')))
    }))
    vi.stubGlobal('navigator', { ...navigator, locks: { request } })
    // 앞 테스트에서 이름표를 쥐지 않은 새 모듈로 확인
    vi.resetModules()
    const fresh = await import('@/utils/session')
    await fresh.restoreSession()
    vi.unstubAllGlobals()
    expect(request).toHaveBeenCalled()
    expect(fresh.readToken()).toBeNull()
  })
})

describe('30분 동안 쓰지 않으면 로그아웃', () => {
  let stop
  const onIdle = vi.fn(() => writeToken(null))
  const onPing = vi.fn()
  beforeEach(() => {
    vi.useFakeTimers()
    vi.clearAllMocks()
    sessionStorage.clear()
    writeToken('abc')
    stop = watchIdle({ onIdle, onPing })
  })
  afterEach(() => {
    stop()
    vi.useRealTimers()
  })

  it('쓰지 않으면 30분에 한 번만', () => {
    vi.advanceTimersByTime(29 * MIN)
    expect(onIdle).not.toHaveBeenCalled()
    vi.advanceTimersByTime(5 * MIN)
    expect(onIdle).toHaveBeenCalledTimes(1)
  })

  it('쓰고 있으면 이어지고, 가끔 서버에 알림', () => {
    for (let i = 0; i < 6; i += 1) {
      vi.advanceTimersByTime(10 * MIN)
      window.dispatchEvent(new Event('keydown'))
    }
    expect(onIdle).not.toHaveBeenCalled()
    expect(onPing).toHaveBeenCalledTimes(6)
  })

  it('컴퓨터가 잠들었다 깨서 움직임이 먼저 와도 로그아웃', () => {
    vi.setSystemTime(Date.now() + 40 * MIN) // 타이머는 돌지 않고 시간만 지남
    window.dispatchEvent(new Event('pointermove'))
    expect(onIdle).toHaveBeenCalledTimes(1)
  })

  it('로그인하지 않았으면 아무것도 하지 않음', () => {
    writeToken(null)
    vi.advanceTimersByTime(60 * MIN)
    window.dispatchEvent(new Event('keydown'))
    expect(onIdle).not.toHaveBeenCalled()
    expect(onPing).not.toHaveBeenCalled()
  })
})
