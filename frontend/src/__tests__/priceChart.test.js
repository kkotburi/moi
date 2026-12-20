import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import PriceLineChart from '@/components/PriceLineChart.vue'
import { niceTicks, pickLabels } from '@/utils/chart'

const points = [
  { surveyed_on: '2026-11-06', price: 4480 },
  { surveyed_on: '2026-11-13', price: 4520 },
  { surveyed_on: '2026-12-04', price: 4610 },
]

describe('niceTicks', () => {
  it('값을 모두 감싸고 간격이 일정함', () => {
    for (const values of [[4480, 4520, 4610], [990], [32900, 33100], [100, 5000], [3, 4]]) {
      const ticks = niceTicks(values)
      expect(ticks[0]).toBeLessThanOrEqual(Math.min(...values))
      expect(ticks.at(-1)).toBeGreaterThanOrEqual(Math.max(...values))
      expect(ticks.length).toBeGreaterThanOrEqual(3)
      expect(ticks.length).toBeLessThanOrEqual(6)
      expect(new Set(ticks.slice(1).map((t, i) => t - ticks[i])).size).toBe(1)
    }
  })
})

describe('pickLabels', () => {
  it('마지막 날짜는 남기고 가까운 것은 건너뜀', () => {
    expect(pickLabels([{ x: 0 }, { x: 30 }, { x: 60 }, { x: 90 }], 48).map((d) => d.x)).toEqual([30, 90])
  })
})

describe('PriceLineChart', () => {
  it('조사일마다 점을 찍고, 가로 간격은 날짜 차이를 따르고, 마지막 가격을 보여 줌', () => {
    const w = mount(PriceLineChart, { props: { points } })
    const xs = w.findAll('circle').map((c) => Number(c.attributes('cx')))
    expect(xs).toHaveLength(3)
    expect((xs[2] - xs[1]) / (xs[1] - xs[0])).toBeCloseTo(3) // 3주 : 1주
    expect(w.find('[data-test="last-price"]').text()).toBe('4,610원')
    expect(w.findAll('tbody tr')).toHaveLength(3)
  })

  it('키보드로 조사일을 옮기며 값을 봄', async () => {
    const w = mount(PriceLineChart, { props: { points } })
    const svg = w.find('svg')
    await svg.trigger('focus')
    expect(w.find('[data-test="chart-tip"]').text()).toContain('2026-12-04')
    await svg.trigger('keydown', { key: 'ArrowLeft' })
    expect(w.find('[data-test="chart-tip"]').text()).toContain('4,520원')
    await svg.trigger('blur')
    expect(w.find('[data-test="chart-tip"]').exists()).toBe(false)
  })

  it('조사일이 하나여도 그림, 없으면 아무것도 안 그림', () => {
    expect(mount(PriceLineChart, { props: { points: points.slice(0, 1) } }).find('circle').attributes('cx')).not.toContain('NaN')
    const observe = vi.fn()
    vi.stubGlobal('ResizeObserver', class { observe = observe; disconnect() {} })
    expect(mount(PriceLineChart, { props: { points: [] } }).find('svg').exists()).toBe(false)
    expect(observe.mock.calls[0][0]).toBeInstanceOf(HTMLElement) // 기록이 없어도 너비를 잴 상자는 있음
    vi.unstubAllGlobals()
  })
})
