<script setup>
// 간이 검사 결과의 축별 기울기. scores: {"P": 12, "I": 6, ...}
import { computed } from 'vue'

const props = defineProps({
  axes: { type: Array, required: true },
  scores: { type: Object, required: true },
  code: { type: String, default: '' },
})

const rows = computed(() =>
  props.axes
    .map((a, i) => {
      const left = props.scores[a.left_letter] ?? 0
      const right = props.scores[a.right_letter] ?? 0
      if (left + right === 0) return null
      const leftPct = Math.round((left / (left + right)) * 100)
      // 점수가 같으면 서버가 첫 문항으로 정하므로, 실제 결과 글자(code)를 우선함
      const picked = props.code[i] || (left >= right ? a.left_letter : a.right_letter)
      return { ...a, leftPct, rightPct: 100 - leftPct, leftOn: picked === a.left_letter }
    })
    .filter(Boolean),
)
</script>

<template>
  <div class="axis-bars">
    <div v-for="r in rows" :key="r.id" class="row-item">
      <span class="side" :class="{ on: r.leftOn }">{{ r.left_label }} {{ r.left_letter }} <b>{{ r.leftPct }}%</b></span>
      <div class="track" :aria-label="`${r.left_label} ${r.leftPct}%, ${r.right_label} ${r.rightPct}%`">
        <div class="fill left" :class="{ on: r.leftOn }" :style="{ width: `${r.leftPct}%` }"></div>
        <div class="fill right" :class="{ on: !r.leftOn }" :style="{ width: `${r.rightPct}%` }"></div>
      </div>
      <span class="side end" :class="{ on: !r.leftOn }"><b>{{ r.rightPct }}%</b> {{ r.right_letter }} {{ r.right_label }}</span>
    </div>
  </div>
</template>

<style scoped>
.axis-bars { display: grid; gap: 0.6rem; }
.row-item { display: grid; grid-template-columns: 7.5rem minmax(0, 1fr) 7.5rem; gap: 0.6rem; align-items: center; font-size: 0.85rem; }
.side { color: var(--moi-text-sub); white-space: nowrap; }
.side.end { text-align: right; }
.side.on { color: var(--moi-primary); font-weight: 700; }
.track { display: flex; height: 10px; border-radius: 99px; overflow: hidden; background: #edf0f4; gap: 2px; }
.fill { background: #d5dbe5; }
.fill.on { background: var(--moi-primary); }
@media (max-width: 575px) {
  .row-item { grid-template-columns: 1fr 1fr; }
  .track { grid-column: 1 / -1; grid-row: 2; }
}
</style>
