<script setup>
// 날짜별(긴 기간은 일주일씩) 지출 막대. 라이브러리 없이 SVG. points: [{ start, end, amount, count }] 날짜순
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { won } from '@/utils/format'
import { pickLabels } from '@/utils/chart'

const props = defineProps({
  points: { type: Array, required: true },
  unit: { type: String, default: 'day' }, // 'day' | 'week'
})
const HEIGHT = 132
const TOP = 22
const BOTTOM = 22

// 글자 크기가 화면 너비에 따라 줄지 않게, 실제 너비에 맞춰 그림
const box = ref(null)
const width = ref(360)
let observer
onMounted(() => {
  if (typeof ResizeObserver === 'undefined') return
  observer = new ResizeObserver(([entry]) => { width.value = Math.max(entry.contentRect.width, 200) })
  observer.observe(box.value)
})
onBeforeUnmount(() => observer?.disconnect())

const top = computed(() => Math.max(...props.points.map((p) => p.amount), 1))
const slot = computed(() => width.value / props.points.length)
const barWidth = computed(() => Math.min(Math.max(slot.value - 2, 2), 24)) // 막대 사이 2px
const bars = computed(() => props.points.map((p, i) => {
  const height = p.amount ? Math.max((p.amount / top.value) * (HEIGHT - TOP - BOTTOM), 3) : 0
  const x = (i + 0.5) * slot.value
  return { ...p, x, height, y: HEIGHT - BOTTOM - height, path: roundedTop(x - barWidth.value / 2, HEIGHT - BOTTOM, barWidth.value, height) }
}))
// 위쪽 모서리만 둥글게, 아래는 기준선에 붙임
function roundedTop(x, bottom, w, h) {
  const r = Math.min(4, w / 2, h)
  return `M${x},${bottom}v${r - h}q0,${-r} ${r},${-r}h${w - 2 * r}q${r},0 ${r},${r}v${h - r}z`
}

const shortDate = (iso) => `${Number(iso.slice(5, 7))}/${Number(iso.slice(8, 10))}`
const rangeText = (p) => (p.start === p.end ? shortDate(p.start) : `${shortDate(p.start)}~${shortDate(p.end)}`)
const labels = computed(() => pickLabels(bars.value, 46))
const peak = computed(() => bars.value.reduce((a, b) => (b.amount > a.amount ? b : a)))
const clampX = (x, half) => Math.min(Math.max(x, half), width.value - half)

// 마우스·손가락·키보드(←→)로 막대 하나의 값을 보여 줌
const active = ref(null)
const current = computed(() => bars.value[active.value])
watch(() => props.points, () => { active.value = null })
function onMove(event) {
  const x = event.clientX - box.value.getBoundingClientRect().left
  active.value = Math.min(Math.max(Math.floor(x / slot.value), 0), props.points.length - 1)
}
function onKey(event) {
  const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key]
  if (!step) return
  event.preventDefault()
  active.value = Math.min(Math.max((active.value ?? props.points.length - 1) + step, 0), props.points.length - 1)
}
const name = computed(() => (props.unit === 'day' ? '날짜별 지출' : '일주일씩 묶은 지출'))
</script>

<template>
  <div ref="box" class="chart">
    <div class="stat-label">{{ name }}</div>
    <svg :width="width" :height="HEIGHT" role="img" tabindex="0" data-test="spending-chart"
         :aria-label="`${name} 막대그래프. 가장 많이 쓴 때는 ${rangeText(peak)} ${won(peak.amount)}`"
         @pointermove="onMove" @pointerdown="onMove" @pointerleave="active = null"
         @focus="active ??= points.length - 1" @blur="active = null" @keydown="onKey">
      <rect v-if="current" :x="current.x - slot / 2" :y="TOP" :width="slot" :height="HEIGHT - TOP - BOTTOM" class="hover" />
      <line x1="0" :x2="width" :y1="HEIGHT - BOTTOM" :y2="HEIGHT - BOTTOM" class="base" />
      <template v-for="(b, i) in bars" :key="b.start">
        <path v-if="b.height" :d="b.path" class="bar" :class="{ dim: current && i !== active, peak: b === peak }" data-test="bar" />
      </template>
      <text v-if="!current" :x="clampX(peak.x, 34)" :y="peak.y - 6" text-anchor="middle" class="value">{{ won(peak.amount) }}</text>
      <text v-for="l in labels" :key="l.start" :x="clampX(l.x, 16)" :y="HEIGHT - 6" text-anchor="middle" class="axis">{{ shortDate(l.start) }}</text>
    </svg>
    <div v-if="current" class="tip" data-test="chart-tip" :style="{ left: `${clampX(current.x, 62)}px` }">
      <strong>{{ current.count ? won(current.amount) : '기록 없음' }}</strong>
      <span>{{ rangeText(current) }}<template v-if="current.count"> · {{ current.count }}건</template></span>
    </div>
    <details class="small mt-1">
      <summary class="text-secondary">표로 보기</summary>
      <div class="table-box">
        <table class="table table-sm mb-0 mt-2">
          <thead><tr><th>날짜</th><th class="text-end">결제</th><th class="text-end">지출</th></tr></thead>
          <tbody>
            <tr v-for="p in points.filter((p) => p.count)" :key="p.start">
              <td>{{ rangeText(p) }}</td><td class="text-end">{{ p.count }}건</td><td class="text-end">{{ won(p.amount) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </details>
  </div>
</template>

<style scoped>
.chart { position: relative; }
svg { display: block; max-width: 100%; touch-action: pan-y; }
svg:focus-visible { outline: 2px solid var(--moi-primary); outline-offset: 2px; border-radius: var(--moi-radius); }
.base { stroke: var(--moi-border); stroke-width: 1; }
.bar { fill: var(--moi-mute); }
.bar.peak { fill: var(--moi-aqua); } /* 가장 많이 쓴 때 */
.bar.dim { opacity: .45; }
.hover { fill: var(--moi-well); }
.axis { fill: var(--moi-text-sub); font-size: 12px; font-variant-numeric: tabular-nums; }
.value { fill: var(--moi-navy); font-size: 12px; font-weight: 700; }
.tip {
  position: absolute; top: 0; transform: translateX(-50%); pointer-events: none; white-space: nowrap;
  display: flex; flex-direction: column; align-items: center; padding: 0.25rem 0.5rem;
  background: #fff; border: 1px solid var(--moi-border); border-radius: var(--moi-radius); box-shadow: 0 4px 12px rgba(16, 24, 40, 0.12);
}
.tip strong { color: var(--moi-navy); font-size: 0.875rem; }
.tip span { color: var(--moi-text-sub); font-size: 0.75rem; }
.table-box { max-height: 220px; overflow-y: auto; }
summary { cursor: pointer; width: fit-content; }
</style>
