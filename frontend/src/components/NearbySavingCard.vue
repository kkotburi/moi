<script setup>
// 소비 분석 → 주변 절약 판매처: 많이 쓴 분야를 더 싸게 살 수 있는 곳으로 안내
// 무엇을 샀는지는 알 수 없으므로 예상 절약액은 보여 주지 않음
import { computed } from 'vue'
import { nearbyQueryOf } from '@/utils/categories'
import { won } from '@/utils/format'
import { savedRegion } from '@/utils/nearbyRegion'

const props = defineProps({ rows: { type: Array, required: true } }) // 요약의 by_category
const items = computed(() => props.rows
  .filter((row) => row.amount > 0 && nearbyQueryOf(row.code))
  .sort((a, b) => b.amount - a.amount).slice(0, 2)
  .map((row) => ({ ...row, to: { name: 'nearby', query: nearbyQueryOf(row.code) } })))
const { sigungu } = savedRegion()
</script>

<template>
  <div v-if="items.length" class="card mt-4" data-test="nearby-card"><div class="card-body">
    <h6 class="fw-bold mb-1"><i class="bi bi-geo-alt me-1"></i>더 싸게 살 수 있는 곳</h6>
    <p class="small text-secondary">{{ sigungu || '우리 지역' }}에서 같은 상품·메뉴를 싸게 파는 곳을 찾아보세요.</p>
    <div class="d-flex flex-wrap gap-2">
      <RouterLink v-for="item in items" :key="item.code" :to="item.to" class="btn btn-sm btn-outline-secondary">
        {{ item.name }} {{ won(item.amount) }} · 싼 곳 찾기 <i class="bi bi-arrow-right"></i>
      </RouterLink>
    </div>
  </div></div>
</template>
