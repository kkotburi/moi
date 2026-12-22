<script setup>
// 시뮬레이션 2: 절약 방법 비교 (rule-compare). 규칙으로 만든 후보라 'AI 추천'이라고 쓰지 않음
import { percent, won } from '@/utils/format'
import { goalText, ruleOf } from '@/utils/simulation'

defineProps({
  candidates: { type: Array, required: true },
  days: { type: Number, required: true },
  type: { type: String, default: '' }, // 지금 목표 (같은 카드를 켜 둠)
  value: { type: Number, default: null },
  loading: Boolean,
  error: { type: String, default: '' },
})
const emit = defineEmits(['pick', 'retry'])
const KEEP = {
  max_unit_price: '사는 횟수는 그대로예요',
  max_count: '한 번에 쓰는 돈은 그대로예요',
  max_daily_amount: '횟수는 상관없고 하루 합계만 지켜요',
}
</script>

<template>
  <div class="card h-100"><div class="card-body">
    <h6 class="fw-bold mb-1">이렇게 줄이면 얼마나 아낄까요?</h6>
    <p class="small text-secondary mb-3">누르면 아래 목표에 바로 들어가요. 평소 소비를 바탕으로 정한 예시라 더 쉽게 바꿔도 돼요.</p>
    <p v-if="error" class="small text-danger mb-0" role="alert">
      {{ error }} <button type="button" class="btn btn-link btn-sm p-0 align-baseline" @click="emit('retry')">다시 불러오기</button>
    </p>
    <p v-else-if="!candidates.length" class="small text-secondary mb-0" data-test="compare-empty">
      {{ loading ? '계산하는 중...' : '제안할 만한 방법이 없어요. 아래에서 목표를 직접 정해 보세요.' }}
    </p>
    <div v-else class="d-grid gap-2" :class="{ loading }">
      <button v-for="c in candidates" :key="`${c.rule_type}:${c.rule_value}`" type="button" class="way" :disabled="loading"
              :class="{ on: c.rule_type === type && c.rule_value === value }" :aria-pressed="c.rule_type === type && c.rule_value === value"
              data-test="way" @click="emit('pick', c)">
        <span class="way-main">
          <span class="fw-bold d-block">{{ goalText(c.rule_type, c.rule_value) }}</span>
          <span class="small text-secondary d-block">{{ ruleOf(c.rule_type).label }} · {{ KEEP[c.rule_type] }}</span>
          <span v-if="c.substitute" class="small text-secondary d-block">{{ c.substitute.label }}에 쓸 {{ won(c.substitute.cost) }}은 뺐어요</span>
        </span>
        <span class="text-end flex-shrink-0">
          <span class="fw-bold text-positive d-block">{{ won(c.saving) }}</span>
          <span class="small text-secondary d-block">{{ days }}일 · {{ percent(c.saving_rate) }} 절약</span>
        </span>
      </button>
    </div>
  </div></div>
</template>

<style scoped>
.way {
  display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; width: 100%; text-align: left;
  background: #fff; color: inherit; border: 1px solid var(--moi-border); border-radius: var(--moi-radius); padding: 0.7rem 0.9rem;
}
.way:hover { background: var(--moi-well); }
.way:focus-visible { outline: 2px solid var(--moi-primary); outline-offset: 2px; }
.way.on { background: var(--moi-primary-soft); border-color: var(--moi-primary); }
.way-main { min-width: 0; }
.loading { opacity: .5; }
</style>
