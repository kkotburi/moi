<script setup>
// 카테고리별 금액·비율 막대 (분석 요약의 by_category, 많이 쓴 순). 가장 많이 쓴 곳만 대표색
import { percent, won } from '@/utils/format'

defineProps({ rows: { type: Array, default: () => [] } })
</script>

<template>
  <div>
    <div v-for="(row, i) in rows" :key="row.category" class="mb-2">
      <div class="d-flex justify-content-between small">
        <span>{{ row.name }}</span>
        <span>{{ won(row.amount) }} ({{ percent(row.ratio) }})</span>
      </div>
      <div class="progress" style="height: 8px">
        <div class="progress-bar" :class="{ 'bg-secondary': i > 0 }" :style="{ width: percent(row.ratio) }"></div>
      </div>
    </div>
    <p v-if="!rows.length" class="small text-secondary mb-0">이 기간에 기록이 없어요.</p>
  </div>
</template>
