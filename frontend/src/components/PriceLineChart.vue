<script setup>
// 조사일별 가격 선그래프 (라이브러리 없이 SVG). points: [{ surveyed_on: 'YYYY-MM-DD', price }] 날짜순
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { won } from '@/utils/format'
import { niceTicks, pickLabels } from '@/utils/chart'

const props = defineProps({ points: { type: Array, default: () => [] } })

const HEIGHT = 220
const PAD = { top: 26, right: 34, bottom: 28, left: 62 }

// 글자 크기가 화면 너비에 따라 줄지 않게, 실제 너비에 맞춰 그림
const box = ref(null)
const width = ref(560)
let observer
onMounted(() => {
  if (typeof ResizeObserver === 'undefined') return
  observer = new ResizeObserver(([entry]) => { width.value = Math.max(entry.contentRect.width, 240) })
  observer.observe(box.value)
})
onBeforeUnmount(() => observer?.disconnect())

const dayOf = (iso) => Date.parse(`${iso}T00:00:00Z`)
const shortDate = (iso) => `${Number(iso.slice(5, 7))}/${Number(iso.slice(8, 10))}`

const ticks = computed(() => niceTicks(props.points.map((p) => p.price)))
const dots = computed(() => {
  if (!props.points.length) return []
  const first = dayOf(props.points[0].surveyed_on)
  const span = dayOf(props.points.at(-1).surveyed_on) - first
  const low = ticks.value[0]
  const high = ticks.value.at(-1)
  const innerWidth = width.value - PAD.left - PAD.right
  const innerHeight = HEIGHT - PAD.top - PAD.bottom
  return props.points.map((p) => ({
    ...p,
    // 가로 간격은 조사일 사이의 실제 날짜 차이를 따름
    x: PAD.left + (span ? ((dayOf(p.surveyed_on) - first) / span) * innerWidth : innerWidth / 2),
    y: PAD.top + (1 - (p.price - low) / (high - low)) * innerHeight,
  }))
})
const tickY = (value) => {
  const low = ticks.value[0]
  return PAD.top + (1 - (value - low) / (ticks.value.at(-1) - low)) * (HEIGHT - PAD.top - PAD.bottom)
}
const path = computed(() => dots.value.map((d, i) => `${i ? 'L' : 'M'}${d.x.toFixed(1)},${d.y.toFixed(1)}`).join(' '))
const dateLabels = computed(() => pickLabels(dots.value, 48))
const last = computed(() => dots.value.at(-1))

// 마우스·손가락·키보드(←→)로 가장 가까운 조사일의 값을 보여 줌
const active = ref(null)
const current = computed(() => dots.value[active.value])
watch(() => props.points, () => { active.value = null }) // 다른 상품으로 바뀌면 처음 상태로
function onMove(event) {
  const x = event.clientX - box.value.getBoundingClientRect().left
  let best = 0
  dots.value.forEach((d, i) => { if (Math.abs(d.x - x) < Math.abs(dots.value[best].x - x)) best = i })
  active.value = best
}
function onKey(event) {
  const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key]
  if (!step) return
  event.preventDefault()
  const from = active.value ?? dots.value.length - 1
  active.value = Math.min(Math.max(from + step, 0), dots.value.length - 1)
}
const label = computed(() => props.points.length
  ? `조사일별 가격 선그래프. ${props.points[0].surveyed_on} ${won(props.points[0].price)}에서 ${props.points.at(-1).surveyed_on} ${won(props.points.at(-1).price)}`
  : '')
</script>

<template>
  <div ref="box" class="chart">
    <svg v-if="dots.length" :width="width" :height="HEIGHT" role="img" :aria-label="label" tabindex="0" data-test="price-chart"
         @pointermove="onMove" @pointerdown="onMove" @pointerleave="active = null"
         @focus="active ??= dots.length - 1" @blur="active = null" @keydown="onKey">
      <g v-for="t in ticks" :key="t">
        <line :x1="PAD.left" :x2="width - PAD.right" :y1="tickY(t)" :y2="tickY(t)" class="grid" />
        <text :x="PAD.left - 10" :y="tickY(t) + 4" text-anchor="end" class="axis" data-test="tick">{{ won(t) }}</text>
      </g>
      <text v-for="d in dateLabels" :key="d.surveyed_on" :x="d.x" :y="HEIGHT - 8" text-anchor="middle" class="axis">{{ shortDate(d.surveyed_on) }}</text>
      <line v-if="current" :x1="current.x" :x2="current.x" :y1="PAD.top" :y2="HEIGHT - PAD.bottom" class="cross" />
      <path :d="path" class="line" />
      <circle v-for="(d, i) in dots" :key="d.surveyed_on" :cx="d.x" :cy="d.y" :r="i === active ? 6 : 4" class="dot" />
      <text v-if="!current" :x="last.x" :y="last.y - 12" text-anchor="middle" class="value" data-test="last-price">{{ won(last.price) }}</text>
    </svg>
    <div v-if="current" class="tip" data-test="chart-tip"
         :style="{ left: `${Math.min(Math.max(current.x, 56), width - 56)}px`, top: `${current.y - 12}px` }">
      <strong>{{ won(current.price) }}</strong>
      <span>{{ current.surveyed_on }}</span>
    </div>

    <details v-if="dots.length" class="small mt-1">
      <summary class="text-secondary">표로 보기</summary>
      <table class="table table-sm mb-0 mt-2">
        <thead><tr><th>조사일</th><th class="text-end">가격</th></tr></thead>
        <tbody>
          <tr v-for="p in points" :key="p.surveyed_on"><td>{{ p.surveyed_on }}</td><td class="text-end">{{ won(p.price) }}</td></tr>
        </tbody>
      </table>
    </details>
  </div>
</template>

<style scoped>
.chart { position: relative; }
svg { display: block; max-width: 100%; touch-action: pan-y; }
svg:focus-visible { outline: 2px solid var(--moi-primary); outline-offset: 2px; border-radius: var(--moi-radius); }
.grid { stroke: var(--moi-border); stroke-width: 1; }
.cross { stroke: var(--moi-text-sub); stroke-width: 1; }
.axis { fill: var(--moi-text-sub); font-size: 12px; font-variant-numeric: tabular-nums; }
.line { fill: none; stroke: var(--moi-primary); stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.dot { fill: var(--moi-primary); stroke: #fff; stroke-width: 2; }
.value { fill: var(--moi-navy); font-size: 13px; font-weight: 700; }
.tip {
  position: absolute; transform: translate(-50%, -100%); pointer-events: none; white-space: nowrap;
  display: flex; flex-direction: column; align-items: center; padding: 0.25rem 0.5rem;
  background: #fff; border: 1px solid var(--moi-border); border-radius: var(--moi-radius); box-shadow: 0 4px 12px rgba(16, 24, 40, 0.12);
}
.tip strong { color: var(--moi-navy); font-size: 0.875rem; }
.tip span { color: var(--moi-text-sub); font-size: 0.75rem; }
summary { cursor: pointer; width: fit-content; }
</style>
