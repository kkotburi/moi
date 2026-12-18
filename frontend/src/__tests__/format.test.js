import { afterEach, describe, expect, it, vi } from 'vitest'
import { addDays, daysBetween, percent, periodProgress, relativeTime, savingClass, savingText, withObject, won } from '@/utils/format'

describe('금액·비율 표시', () => {
  it('원 단위 쉼표', () => {
    expect(won(1234500)).toBe('1,234,500원')
    expect(won(null)).toBe('0원')
  })
  it('비율은 소수 첫째 자리까지', () => {
    expect(percent(0.2615)).toBe('26.2%')
  })
})

describe('절약액 표시', () => {
  it.each([
    [10000, '10,000원 절약', 'text-positive'],
    [-10000, '10,000원 증가', 'text-negative'],
    [0, '지출 변화 없음', 'text-secondary'],
    [null, '지출 변화 없음', 'text-secondary'],
  ])('%s → %s', (amount, text, cls) => {
    expect(savingText(amount)).toBe(text)
    expect(savingClass(amount)).toBe(cls)
  })
})

describe('받침에 맞는 조사', () => {
  it.each([
    ['외식', '외식을'], ['문화·여가', '문화·여가를'], ['카페·간식', '카페·간식을'], ['기타', '기타를'], ['SSM', 'SSM을(를)'],
  ])('%s → %s', (word, expected) => expect(withObject(word)).toBe(expected))
})

describe('날짜 계산', () => {
  afterEach(() => vi.useRealTimers())

  it('기간 일수는 양 끝 포함', () => {
    expect(daysBetween('2026-12-01', '2026-12-14')).toBe(14)
    expect(addDays('2026-12-31', 1)).toBe('2027-01-01')
  })
  it('챌린지 진행률은 0~1 사이', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-10T12:00:00'))
    expect(periodProgress('2026-12-01', '2026-12-20')).toBeCloseTo(10 / 20)
    expect(periodProgress('2027-01-01', '2027-01-10')).toBe(0)
    expect(periodProgress('2026-11-01', '2026-11-10')).toBe(1)
  })
  it('상대 시간', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-14T12:00:00Z'))
    expect(relativeTime('2026-12-14T11:59:30Z')).toBe('방금 전')
    expect(relativeTime('2026-12-14T09:00:00Z')).toBe('3시간 전')
    expect(relativeTime('2026-12-12T12:00:00Z')).toBe('2일 전')
  })
})
