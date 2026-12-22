<script setup>
// 시뮬레이션 1: 지금 얼마나 쓰는지 (rule-preview 를 규칙 없이 부른 응답)
import { computed } from 'vue'
import SpendingBars from '@/components/SpendingBars.vue'
import { percent, won } from '@/utils/format'
import { frequencyText } from '@/utils/simulation'

const props = defineProps({
  base: { type: Object, required: true },
  title: { type: String, required: true },
  basis: { type: String, required: true },
})
const emit = defineEmits(['quick'])

const baseline = computed(() => props.base.baseline)
const quality = computed(() => props.base.data_quality)
const QUALITY = {
  low: { text: '기록 부족', tone: 'text-bg-warning' },
  fair: { text: '참고 가능한 기록', tone: 'text-bg-light' },
  good: { text: '비교적 충분한 기록', tone: 'text-bg-success' },
}
const compare = computed(() => props.base.comparison)
const diffText = computed(() => {
  const { diff, diff_rate: rate } = compare.value
  if (!diff) return '평균과 같아요'
  return `평균보다 ${won(Math.abs(diff))} (${percent(Math.abs(rate))}) ${diff > 0 ? '많아요' : '적어요'}`
})
</script>

<template>
  <div class="card h-100"><div class="card-body">
    <div class="d-flex justify-content-between align-items-center gap-2 mb-2">
      <h6 class="fw-bold mb-0">{{ title }} 소비 진단</h6>
      <span class="badge text-bg-light flex-shrink-0">{{ baseline.source === 'quick' ? '입력값' : '내 기록' }} · {{ base.days }}일</span>
    </div>
    <p class="small text-secondary mb-3">
      {{ base.start }} ~ {{ base.end }} · {{ basis }}
      <template v-if="base.effective_days && base.effective_days < base.requested_days"> · 오늘까지만 계산</template>
    </p>
    <div class="d-flex flex-wrap justify-content-between align-items-end gap-2 mb-3">
      <div>
        <div class="stat-label">이 기간 지출</div>
        <div class="stat-value" data-test="base-cost">{{ won(baseline.base_cost) }}</div>
      </div>
      <span v-if="QUALITY[quality?.level]" class="badge mb-2" :class="QUALITY[quality.level].tone" data-test="quality">{{ QUALITY[quality.level].text }}</span>
    </div>

    <div v-if="quality?.level === 'low'" class="alert alert-warning small py-2" role="status" data-test="quality-warning">
      {{ quality.warnings.join(' ') }}
      <button type="button" class="btn btn-link btn-sm p-0 align-baseline" data-test="quality-quick" @click="emit('quick')">간편 입력으로 계산하기</button>
    </div>

    <SpendingBars v-if="base.chart" class="mb-3" :points="base.chart.points" :unit="base.chart.unit" />

    <dl class="row small mb-0">
      <dt class="col-6 text-secondary fw-normal">결제 건수</dt>
      <dd class="col-6 text-end">{{ baseline.count }}건<template v-if="baseline.source === 'ledger' && baseline.count"> ({{ baseline.active_days }}일)</template></dd>
      <dt class="col-6 text-secondary fw-normal">결제 빈도</dt><dd class="col-6 text-end" data-test="frequency">{{ frequencyText(baseline) }}</dd>
      <template v-if="baseline.daily_count >= 1">
        <dt class="col-6 text-secondary fw-normal">일주일 평균</dt><dd class="col-6 text-end" data-test="weekly">{{ baseline.weekly_count }}건</dd>
      </template>
      <dt class="col-6 text-secondary fw-normal">결제 1건 평균</dt>
      <dd class="col-6 text-end mb-0">{{ baseline.unit_price === null ? '계산 불가' : won(baseline.unit_price) }}</dd>
    </dl>

    <!-- 비교할 통계가 있을 때만 -->
    <template v-if="compare.available">
      <hr />
      <div class="small" data-test="comparison">
        <div class="fw-semibold mb-1">같은 {{ compare.household_size }}인 가구와 비교 ({{ compare.label }})</div>
        <div class="d-flex justify-content-between"><span>나 (한 달로 치면)</span><span>{{ won(compare.my_monthly) }}</span></div>
        <div class="d-flex justify-content-between"><span>{{ compare.household_size }}인 가구 월평균</span><span>{{ won(compare.average) }}</span></div>
        <div class="fw-semibold mt-1" data-test="comparison-diff">{{ diffText }}</div>
        <p class="text-secondary mb-0 mt-1">
          {{ compare.source }} {{ compare.year }}년. 평균은 가구 전체가 쓴 돈이라, 내가 쓴 돈만 적었다면 기준이 달라요.
          <template v-if="compare.household_size === 3">3인 이상 가구도 3인 가구 평균과 비교해요.</template>
        </p>
      </div>
    </template>
  </div></div>
</template>
