<script setup>
// 시뮬레이션 4: 예상 결과. 금액은 모두 서버 값이고 화면은 막대 너비만 정함
import { computed } from 'vue'
import { percent, savingClass, won } from '@/utils/format'

const props = defineProps({
  result: { type: Object, default: null },
  days: { type: Number, required: true },
  ruleText: { type: String, default: '' },
  several: Boolean,
  outdated: Boolean,
  error: { type: String, default: '' },
  lowQuality: Boolean, // 기록이 적어 늘려 잡은 금액은 참고만
})
const emit = defineEmits(['retry'])

const showMonthly = computed(() => props.days !== 30) // 30일이면 '한 달로 치면'이 같은 숫자
const sub = computed(() => props.result?.substitute)
const parts = computed(() => {
  const r = props.result
  return [
    { key: 'spent', label: '그대로 쓰는 돈', amount: r.spent_cost },
    ...(sub.value?.cost ? [{ key: 'sub', label: '대신 쓰는 돈', amount: sub.value.cost }] : []),
    { key: 'save', label: '아끼는 돈', amount: r.saving },
  ]
})
const subText = computed(() => {
  const s = sub.value
  const average = props.several || s.capped ? '평균 약 ' : ''
  return `${s.label} ${s.count_basis === 'estimated' ? '약 ' : ''}${s.count}번 × ${average}${won(s.unit_cost)} = ${won(s.cost)}`
})
</script>

<template>
  <div class="sum" :class="{ outdated }" :aria-busy="outdated" data-test="sum">
    <p v-if="error" class="text-danger small mb-0" role="alert">
      {{ error }} <button type="button" class="btn btn-link btn-sm p-0 align-baseline" data-test="retry-result" @click="emit('retry')">다시 계산하기</button>
    </p>
    <p v-else-if="!result" class="small text-secondary mb-0">{{ outdated ? '계산 중...' : '목표를 정하면 계산해요.' }}</p>
    <template v-else>
      <div class="d-flex flex-wrap justify-content-between align-items-end gap-1">
        <span class="fw-semibold">{{ days }}일간 {{ result.saving < 0 ? '늘어나는 지출' : '예상 절약액' }}</span>
        <span class="saving fw-bold" :class="savingClass(result.saving)" data-test="saving">{{ won(Math.abs(result.saving)) }}</span>
      </div>
      <p class="small mb-3">
        지금 {{ won(result.base_cost) }} → 목표대로면 <strong>{{ won(result.expected_cost) }}</strong>
        <template v-if="result.saving"> ({{ percent(Math.abs(result.saving_rate)) }} {{ result.saving > 0 ? '감소' : '증가' }})</template>
      </p>

      <template v-if="result.saving > 0">
        <div class="stack" role="img" data-test="stack"
             :aria-label="`지금 지출 ${won(result.base_cost)}: ${parts.map((p) => `${p.label} ${won(p.amount)}`).join(', ')}`">
          <span v-for="p in parts.filter((p) => p.amount)" :key="p.key" :class="p.key" :style="{ flexGrow: p.amount }" :title="`${p.label} ${won(p.amount)}`"></span>
        </div>
        <dl class="legend small mb-3">
          <div v-for="p in parts" :key="p.key">
            <dt><i :class="p.key" aria-hidden="true"></i>{{ p.label }}</dt>
            <dd :data-test="`part-${p.key}`">{{ won(p.amount) }}</dd>
          </div>
        </dl>
      </template>
      <!-- 절약이 없으면 막대가 뜻을 잘못 전해서 문장으로 안내 -->
      <div v-else class="alert alert-warning small py-2 mb-3" role="status" data-test="no-saving">
        <template v-if="result.saving < 0">대신 쓰는 돈이 줄인 돈({{ won(result.gross_saving) }})보다 커서 지출이 오히려 늘어요. 대신 쓰는 돈을 낮추거나 다른 목표를 골라 보세요.</template>
        <template v-else>이 목표로는 아끼는 돈이 없어요. 목표를 더 낮추거나 다른 방법을 골라 보세요.</template>
      </div>

      <p v-if="sub" class="small text-secondary mb-2" data-test="substitute">
        {{ subText }}을 대신 쓴다고 보고 포함했어요.
        <template v-if="sub.capped">결제 금액이 적은 날은 대신 쓰는 돈도 그 금액까지만 계산했어요.</template>
      </p>
      <div v-if="result.saving > 0" class="d-flex flex-wrap gap-3 small">
        <span v-if="showMonthly" data-test="monthly">한 달로 치면 약 <strong>{{ won(result.monthly_saving) }}</strong></span>
        <span data-test="yearly">1년으로 치면 약 <strong>{{ won(result.yearly_saving) }}</strong></span>
        <span v-if="lowQuality" class="text-secondary">(기록이 적어 참고만 해 주세요)</span>
      </div>
      <details class="small text-secondary mt-2">
        <summary>어떻게 계산했나요?</summary>
        <ul class="mb-0 mt-1 ps-3" data-test="how">
          <li>{{ ruleText }}: {{ result.assumption }}</li>
          <li>줄어든 지출: {{ won(result.base_cost) }} − {{ won(result.spent_cost) }} = {{ won(result.gross_saving) }}</li>
          <li v-if="sub">{{ result.saving < 0 ? '늘어나는 지출' : '예상 절약액' }}: {{ result.saving < 0
            ? `${won(sub.cost)} − ${won(result.gross_saving)}` : `${won(result.gross_saving)} − ${won(sub.cost)}` }} = {{ won(Math.abs(result.saving)) }}</li>
          <li v-if="sub?.count_basis === 'estimated'">줄인 횟수는 실제로 센 것이 아니라 평균으로 어림한 값이에요.</li>
          <li v-if="result.saving > 0">{{ showMonthly ? '한 달·1년' : '1년' }} 금액은 {{ days }}일의 하루 평균을 늘려 잡은 어림값이에요.</li>
          <li>결제 건수로 세기 때문에, 한 번에 여러 개를 샀어도 1건이에요. 실제 절약을 보장하지 않아요.</li>
        </ul>
      </details>
    </template>
  </div>
</template>

<style scoped>
.sum { background: var(--moi-well); border-radius: var(--moi-radius); padding: 1rem; min-height: 260px; } /* 계산 중에도 비슷한 높이 */
.sum > * { transition: opacity .15s; }
.sum.outdated > * { opacity: .45; }
.saving { font-size: 1.75rem; line-height: 1.2; font-variant-numeric: tabular-nums; }
.stack { display: flex; gap: 2px; height: 18px; border-radius: 6px; overflow: hidden; margin-bottom: 0.5rem; }
.stack span { flex-basis: 3px; flex-shrink: 0; min-width: 0; }
.spent { background: var(--moi-mute); }
.sub { background: #6b7474; }
.save { background: var(--moi-aqua); }
.legend { display: flex; flex-wrap: wrap; gap: 0.25rem 1.25rem; }
.legend dt { font-weight: 400; color: var(--moi-text-sub); }
.legend dd { margin: 0; font-weight: 600; font-variant-numeric: tabular-nums; }
.legend i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 0.25rem; }
summary { cursor: pointer; width: fit-content; }
</style>
