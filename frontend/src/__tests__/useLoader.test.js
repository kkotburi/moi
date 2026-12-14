import { describe, expect, it } from 'vitest'
import { useLoader } from '@/composables/useLoader'
import { errorMessage } from '@/utils/error'

const later = (value, ms) => new Promise((resolve) => setTimeout(() => resolve(value), ms))

describe('useLoader', () => {
  it('늦게 도착한 옛 응답은 버림', async () => {
    const { run, loading } = useLoader()
    const slow = run(() => later('옛 응답', 30))
    const fast = run(() => later('새 응답', 5))
    expect(await fast).toBe('새 응답')
    expect(await slow).toBeUndefined()
    expect(loading.value).toBe(false)
  })

  it('실패하면 서버 메시지를 보여 줌', async () => {
    const { run, error } = useLoader()
    const result = await run(() => Promise.reject({ isAxiosError: true, response: { data: { detail: '권한이 없어요.' } } }))
    expect(result).toBeUndefined()
    expect(error.value).toBe('권한이 없어요.')
  })
})

describe('errorMessage', () => {
  it('서버에 닿지 못하면 연결 안내', () => {
    expect(errorMessage({ isAxiosError: true })).toContain('서버에 연결하지 못했어요')
  })
  it('필드 오류를 한 줄로', () => {
    const e = { isAxiosError: true, response: { data: { amount: ['1억 원 이하로'], spent_on: ['오늘 이후 안 됨'] } } }
    expect(errorMessage(e)).toBe('1억 원 이하로 오늘 이후 안 됨')
  })
  it('HTML 오류 페이지면 기본 문장', () => {
    expect(errorMessage({ isAxiosError: true, response: { data: '<html>' } }, '기본')).toBe('기본')
  })
})
