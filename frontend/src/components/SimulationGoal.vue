<script setup>
// 시뮬레이션 3: 규칙·목표값·대체 비용 정하기. 값은 부모가 들고 있고 바뀐 값만 알림
import { computed } from 'vue'
import { won } from '@/utils/format'
import { MAX_SUBSTITUTE_COST, RULES, frequencyText, goalParts, ruleOf, snapTo } from '@/utils/simulation'

const props = defineProps({
  base: { type: Object, required: true },
  type: { type: String, required: true },
  value: { type: Number, default: null },
  several: Boolean,
  subMode: { type: String, required: true }, // 'default' | 'custom' | 'none'
  subCost: { type: [Number, String], required: true },
  subWrong: Boolean,
})
const emit = defineEmits(['rule', 'value', 'sub-mode', 'sub-cost'])

const ranges = computed(() => props.base.ranges)
const range = computed(() => ranges.value[props.type])
const rule = computed(() => ruleOf(props.type))
const goal = computed(() => goalParts(props.type, props.value))
// 목표 옆에 '지금은 얼마인지'를 같은 단위로 보여 줌
const currentLevel = computed(() => {
  const b = props.base.baseline
  if (props.type === 'max_unit_price') return b.unit_price === null ? '' : `결제 1건 평균 ${won(b.unit_price)}`
  if (props.type === 'max_count') return frequencyText(b)
  // 하루에 쓰는 돈은 쓴 날에 적용되므로 '결제한 날' 평균으로 (안 쓴 날까지 나누면 목표보다 작게 보임)
  return b.active_day_average ? `결제한 날 평균 ${won(b.active_day_average)}` : ''
})

// 숫자 칸에 직접 쓴 값은 범위 안, 단위(step)에 맞게 고친 뒤 계산
function onTyped(event) {
  const fixed = snapTo(range.value, event.target.value === '' ? NaN : Number(event.target.value))
  event.target.value = fixed // 고친 값이 같아도 칸에 보이게
  emit('value', fixed)
}

const defaults = computed(() => props.base.substitute_defaults || [])
const defaultLabel = computed(() => (props.several ? '카테고리마다 정해진 것으로 대신하기' : `기본값: ${defaults.value[0]?.label}`))
const defaultHint = computed(() => {
  const costs = defaults.value.map((d) => (props.several ? `${d.category} ${won(d.unit_cost)}` : won(d.unit_cost)))
  return `1회 약 ${costs.join(', ')} · 서비스가 정한 추정값`
})
const options = computed(() => [
  // 정해 둔 기본값이 없는 카테고리는 기본이 곧 '대신 쓰는 돈 없음'
  ...(defaults.value.length ? [{ mode: 'default', label: defaultLabel.value, hint: defaultHint.value }] : []),
  ...(props.several ? [] : [{ mode: 'custom', label: '대신 쓸 돈 직접 정하기', hint: '줄인 결제 1건마다 드는 돈' }]),
  { mode: defaults.value.length ? 'none' : 'default', label: '대신하지 않고 그냥 줄이기', hint: '추가로 드는 돈 없음' },
])
const showSub = computed(() => props.type !== 'max_unit_price' && options.value.length > 1)
</script>

<template>
  <div class="card h-100"><div class="card-body">
    <h6 class="fw-bold mb-3">목표 정하기</h6>
    <div class="d-grid gap-2 mb-3 rules" role="group" aria-label="줄이는 방법">
      <button v-for="r in RULES" :key="r.type" type="button" class="btn text-start"
              :class="type === r.type ? 'btn-outline-success active-rule' : 'btn-outline-secondary'" :aria-pressed="type === r.type"
              :disabled="!ranges[r.type]?.available" :data-test="`rule-${r.type}`" @click="emit('rule', r.type)">
        <span class="d-block">{{ r.label }}</span>
        <small class="fw-normal text-secondary">{{ ranges[r.type]?.available ? r.hint : ranges[r.type]?.reason }}</small>
      </button>
    </div>

    <div class="goal">
      <div class="d-flex flex-wrap justify-content-between align-items-baseline gap-1 mb-1">
        <span class="fw-semibold">목표</span>
        <span v-if="currentLevel" class="small text-secondary" data-test="current-level">지금 {{ currentLevel }}</span>
      </div>
      <p class="goal-sentence mb-2">
        {{ goal[0] }} <strong class="text-moi" data-test="rule-value">{{ goal[1] }}</strong> {{ goal[2] }}
      </p>
      <div class="goal-control">
        <p v-if="range.min === range.max" class="small text-secondary mb-0" data-test="single-value">
          이미 적게 쓰고 있어서 더 줄일 수 있는 목표는 이것 하나예요. 다른 규칙도 골라 보세요.
        </p>
        <template v-else>
          <div class="d-flex align-items-center gap-2">
            <input type="range" class="form-range flex-grow-1" :min="range.min" :max="range.max" :step="range.step" :value="value"
                   :aria-label="rule.label" @input="emit('value', Number($event.target.value))" />
            <div class="input-group input-group-sm goal-input">
              <input type="number" class="form-control text-end" :min="range.min" :max="range.max" :step="range.step" :value="value"
                     :aria-label="`${rule.label} 직접 입력`" data-test="rule-input" @change="onTyped" />
              <span class="input-group-text">{{ rule.unit }}</span>
            </div>
          </div>
          <div class="d-flex justify-content-between small text-secondary">
            <span>{{ rule.unit === '회' ? `${range.min}회` : won(range.min) }}</span>
            <span>{{ rule.unit === '회' ? `${range.max}회` : won(range.max) }}</span>
          </div>
        </template>
      </div>
    </div>

    <!-- 한 번에 쓰는 돈 규칙은 '더 싼 것으로 바꾸기'라 이미 대신한 셈이어서 고르지 않음 -->
    <fieldset v-if="showSub" class="mt-3" data-test="sub-options">
      <legend class="sub-title">줄인 결제는 어떻게 대신할까요?</legend>
      <div v-for="o in options" :key="o.mode" class="form-check mb-1">
        <input :id="`sub-${o.mode}`" class="form-check-input" type="radio" name="substitute" :checked="subMode === o.mode"
               :data-test="`sub-${o.mode}`" @change="emit('sub-mode', o.mode)" />
        <label class="form-check-label small" :for="`sub-${o.mode}`">{{ o.label }} <span class="text-secondary d-block">{{ o.hint }}</span></label>
      </div>
      <div v-if="subMode === 'custom'" class="ms-4 mt-1">
        <div class="input-group input-group-sm sub-input">
          <input type="number" class="form-control text-end" :class="{ 'is-invalid': subWrong }" min="0" :max="MAX_SUBSTITUTE_COST" step="100"
                 :value="subCost" aria-label="1회 대체 비용" aria-describedby="sub-cost-hint" data-test="sub-cost"
                 @input="emit('sub-cost', $event.target.value === '' ? '' : Number($event.target.value))" />
          <span class="input-group-text">원</span>
        </div>
        <div id="sub-cost-hint" class="small" :class="subWrong ? 'text-danger' : 'text-secondary'" data-test="sub-cost-hint">0~{{ won(MAX_SUBSTITUTE_COST) }} 사이로 입력해 주세요.</div>
      </div>
    </fieldset>
  </div></div>
</template>

<style scoped>
.rules .btn { white-space: normal; }
.active-rule { background: var(--moi-primary-soft); }
.goal { background: #fff; border: 1px solid var(--moi-border); border-radius: var(--moi-radius); padding: 0.9rem 1rem; }
.goal-control { min-height: 55px; } /* 슬라이더 대신 안내 문장이 나와도 같은 높이 */
.goal-sentence { font-size: 1.05rem; }
.goal-sentence strong { font-size: 1.35rem; }
.goal-input { width: 9.5rem; flex-shrink: 0; }
.sub-title { font-size: 0.95rem; font-weight: 600; margin-bottom: 0.5rem; }
.sub-input { max-width: 11rem; }
</style>
