<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { fetchCategories } from '@/api/ledger'
import { fetchChallenges, previewRule } from '@/api/challenges'
import PageHeader from '@/components/PageHeader.vue'
import PeriodPicker from '@/components/PeriodPicker.vue'
import ChallengeCard from '@/components/ChallengeCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import DataSource from '@/components/DataSource.vue'
import ChallengeCreatePanel from '@/components/ChallengeCreatePanel.vue'
import { addDays, percent, today, won } from '@/utils/format'
import { useLoader } from '@/composables/useLoader'

// 카테고리 하나에 규칙 하나를 정하면 예상 절약액을 서버가 계산합니다. (금액 계산은 화면에서 하지 않음)
const RULES = [
  { type: 'max_unit_price', label: '결제 1건 가격 상한', unit: '원', hint: '비싼 결제를 더 싼 대안으로' },
  { type: 'max_count', label: '하루 결제 횟수 상한', unit: '회', hint: '사는 횟수를 줄이기 (0 = 결제 없는 날)' },
  { type: 'max_daily_amount', label: '하루 지출 상한', unit: '원', hint: '하루에 쓰는 돈을 정하기' },
]
const PREVIEW_DELAY = 300

const route = useRoute()
const period = reactive({ start: addDays(today(), -29), end: today() })
const categories = ref([])
const categoryId = ref(null)
const mode = ref('ledger') // 'ledger' 내역 기반 | 'quick' 간편 입력
const quick = reactive({ daily_count: 1, unit_price: 5000 })
const ruleType = ref('')
const ruleValue = ref(0)

const base = ref(null) // 기준 데이터·선택 범위·비교 (규칙 없이 받은 응답)
const result = ref(null)
const joinable = ref([])
const creating = ref(null) // 챌린지 만들기를 연 때의 요청 본문 (규칙이 바뀌면 닫음)

const { error: categoryError, run: runCategories } = useLoader('카테고리를 불러오지 못했어요.')
const { loading: baseLoading, error: baseError, run: runBase } = useLoader('기준 지출을 계산하지 못했어요.')
const { loading: resultLoading, error: resultError, run: runResult } = useLoader('예상 절약액을 계산하지 못했어요.')
const { run: runJoinable } = useLoader()

const category = computed(() => categories.value.find((c) => c.id === categoryId.value))
const ranges = computed(() => base.value?.ranges || {})
const range = computed(() => ranges.value[ruleType.value])
const observedLabel = computed(() => (base.value?.baseline.source === 'quick' ? '입력값' : '관측'))
const currentRule = computed(() => RULES.find((r) => r.type === ruleType.value))
const valueText = computed(() =>
  currentRule.value?.unit === '회'
    ? (ruleValue.value === 0 ? '결제 없는 날' : `하루 ${ruleValue.value}회`)
    : won(ruleValue.value),
)

function requestBody(withRule) {
  const body = { category: categoryId.value, start: period.start, end: period.end }
  if (mode.value === 'quick') {
    body.quick = { daily_count: Number(quick.daily_count).toFixed(1), unit_price: Number(quick.unit_price) }
  }
  if (withRule) Object.assign(body, { rule_type: ruleType.value, rule_value: ruleValue.value })
  return body
}

// 기간·카테고리·입력 방식이 바뀌면 처음부터: 기준 데이터와 범위 → 규칙 고르기 → 결과
async function loadBase() {
  if (!categoryId.value) return
  clearTimeout(timer)
  result.value = null
  creating.value = null
  const res = await runBase(() => previewRule(requestBody(false)))
  if (!res) {
    base.value = null
    return
  }
  base.value = res.data
  pickRule()
  loadJoinable()
}

function middle(r) {
  const steps = Math.floor((r.max - r.min) / r.step)
  return r.min + Math.floor(steps / 2) * r.step
}

// 지금 고른 규칙을 쓸 수 없으면 쓸 수 있는 첫 규칙으로, 값은 범위 안으로
function pickRule() {
  const usable = (t) => ranges.value[t]?.available
  if (!usable(ruleType.value)) ruleType.value = RULES.find((r) => usable(r.type))?.type || ''
  if (!ruleType.value) return
  const r = range.value
  const fits = ruleValue.value >= r.min && ruleValue.value <= r.max && (ruleValue.value - r.min) % r.step === 0
  if (!fits) ruleValue.value = middle(r)
  loadResult()
}

async function loadResult() {
  if (!ruleType.value || !range.value?.available) return
  const res = await runResult(() => previewRule(requestBody(true)))
  if (res) result.value = res.data.result
}

let timer = null
function schedule() {
  clearTimeout(timer)
  timer = setTimeout(loadResult, PREVIEW_DELAY)
}
onBeforeUnmount(() => clearTimeout(timer))

function chooseRule(type) {
  if (!ranges.value[type]?.available || ruleType.value === type) return
  ruleType.value = type
  result.value = null
  creating.value = null
  ruleValue.value = middle(range.value)
  loadResult()
}

function openCreate() {
  creating.value = requestBody(true)
}

function onSlide() {
  result.value = null // 지금 값과 맞지 않는 결과는 지움
  creating.value = null
  schedule()
}

async function loadJoinable() {
  const res = await runJoinable(() => fetchChallenges({ category: categoryId.value, recruiting: true, ordering: 'members' }))
  joinable.value = res ? res.data.results.slice(0, 3) : []
}

async function loadCategories() {
  const res = await runCategories(() => fetchCategories())
  if (!res) return
  categories.value = res.data
  const wanted = route.query.category
  const found = res.data.find((c) => String(c.id) === wanted || c.code === wanted) || res.data.find((c) => c.code === 'cafe')
  categoryId.value = (found || res.data[0])?.id ?? null
}

let quickTimer = null
watch(() => [period.start, period.end, categoryId.value, mode.value], loadBase)
watch(() => [quick.daily_count, quick.unit_price], () => {
  if (mode.value !== 'quick') return
  clearTimeout(quickTimer)
  quickTimer = setTimeout(loadBase, PREVIEW_DELAY)
})
onBeforeUnmount(() => clearTimeout(quickTimer))
loadCategories()
</script>

<template>
  <PageHeader title="챌린지 시뮬레이션" icon="bi-sliders"
              subtitle="카테고리와 규칙을 정하면 지난 기간 지출을 기준으로 얼마를 아낄 수 있는지 계산해요">
    <RouterLink to="/challenges/recommend" class="btn btn-outline-secondary"><i class="bi bi-stars me-1"></i>AI 챌린지 추천</RouterLink>
  </PageHeader>

  <p v-if="categoryError" class="text-danger small">{{ categoryError }}</p>

  <div class="card mb-3"><div class="card-body">
    <div class="d-flex flex-wrap justify-content-between gap-2 mb-3">
      <PeriodPicker v-model:start="period.start" v-model:end="period.end" />
      <div class="btn-group btn-group-sm" role="group" aria-label="입력 방식">
        <button type="button" class="btn" :class="mode === 'ledger' ? 'btn-moi' : 'btn-outline-secondary'" @click="mode = 'ledger'">내 가계부 기준</button>
        <button type="button" class="btn" :class="mode === 'quick' ? 'btn-moi' : 'btn-outline-secondary'" @click="mode = 'quick'">간편 입력</button>
      </div>
    </div>
    <div class="chips">
      <button v-for="c in categories" :key="c.id" type="button" class="chip" :class="{ active: categoryId === c.id }"
              @click="categoryId = c.id">{{ c.name }}</button>
    </div>
    <div v-if="mode === 'quick'" class="row g-2 mt-2">
      <div class="col-sm-6">
        <label class="form-label" for="quick-count">하루 평균 결제 횟수</label>
        <div class="input-group input-group-sm">
          <input id="quick-count" v-model.number="quick.daily_count" type="number" min="0.1" max="20" step="0.1" class="form-control" />
          <span class="input-group-text">회</span>
        </div>
      </div>
      <div class="col-sm-6">
        <label class="form-label" for="quick-price">결제 1건 평균 금액</label>
        <div class="input-group input-group-sm">
          <input id="quick-price" v-model.number="quick.unit_price" type="number" min="100" max="1000000" step="100" class="form-control" />
          <span class="input-group-text">원</span>
        </div>
      </div>
    </div>
  </div></div>

  <p v-if="baseError" class="text-danger small">{{ baseError }}</p>
  <p v-else-if="baseLoading && !base" class="small text-secondary">기준 지출을 계산하는 중...</p>

  <template v-if="base">
    <div class="row g-3">
      <div class="col-lg-5">
        <div class="card h-100"><div class="card-body">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <h6 class="fw-bold mb-0">{{ base.category.name }} 소비 진단</h6>
            <span class="badge text-bg-light">{{ observedLabel }} · {{ base.days }}일</span>
          </div>
          <p class="small text-secondary mb-3">{{ base.start }} ~ {{ base.end }} · {{ base.baseline.basis_label }}</p>
          <div class="stat-label">기준 지출</div>
          <div class="stat-value mb-3" data-test="base-cost">{{ won(base.baseline.base_cost) }}</div>
          <dl class="row small mb-0">
            <dt class="col-6 text-secondary fw-normal">결제 건수</dt><dd class="col-6 text-end">{{ base.baseline.count }}건</dd>
            <dt class="col-6 text-secondary fw-normal">하루 평균</dt><dd class="col-6 text-end">{{ base.baseline.daily_count }}건</dd>
            <dt class="col-6 text-secondary fw-normal">결제 1건 평균</dt>
            <dd class="col-6 text-end">{{ base.baseline.unit_price === null ? '계산 불가' : won(base.baseline.unit_price) }}</dd>
          </dl>
          <hr />
          <div class="small">
            <div class="fw-semibold mb-1">비슷한 가구와 비교</div>
            <template v-if="base.comparison.available">
              <div class="d-flex justify-content-between"><span>나 (30일 환산)</span><span>{{ won(base.comparison.my_monthly) }}</span></div>
              <div class="d-flex justify-content-between"><span>{{ base.comparison.household_size }}인 가구 월평균</span><span>{{ won(base.comparison.average) }}</span></div>
              <p class="text-secondary mb-0 mt-1">{{ base.comparison.source }} {{ base.comparison.year }}년 · '{{ base.comparison.label }}' 항목 · 평균은 개인값이 아니에요</p>
            </template>
            <p v-else class="text-secondary mb-0" data-test="no-comparison">{{ base.comparison.message }}</p>
          </div>
        </div></div>
      </div>

      <div class="col-lg-7">
        <div class="card h-100"><div class="card-body">
          <h6 class="fw-bold mb-3">어떤 규칙으로 줄여 볼까요?</h6>
          <div class="d-grid gap-2 mb-3 rules">
            <button v-for="r in RULES" :key="r.type" type="button" class="btn text-start"
                    :class="ruleType === r.type ? 'btn-outline-success active-rule' : 'btn-outline-secondary'"
                    :disabled="!ranges[r.type]?.available" :data-test="`rule-${r.type}`" @click="chooseRule(r.type)">
              <span class="d-block">{{ r.label }}</span>
              <small class="fw-normal text-secondary">{{ ranges[r.type]?.available ? r.hint : ranges[r.type]?.reason }}</small>
            </button>
          </div>

          <EmptyState v-if="!ruleType" icon="bi-sliders" :message="ranges.max_count?.reason || '고를 수 있는 규칙이 없어요.'">
            <button v-if="mode === 'ledger'" type="button" class="btn btn-sm btn-moi" @click="mode = 'quick'">간편 입력으로 계산하기</button>
          </EmptyState>

          <template v-else>
            <div class="d-flex justify-content-between align-items-center">
              <span class="fw-semibold">목표</span>
              <span class="fs-5 fw-bold text-moi" data-test="rule-value">{{ valueText }}</span>
            </div>
            <input v-model.number="ruleValue" type="range" class="form-range" :min="range.min" :max="range.max" :step="range.step"
                   :aria-label="currentRule.label" @input="onSlide" />
            <div class="d-flex justify-content-between small text-secondary">
              <span>{{ currentRule.unit === '회' ? `${range.min}회` : won(range.min) }}</span>
              <span>{{ currentRule.unit === '회' ? `${range.max}회` : won(range.max) }}</span>
            </div>

            <div class="sum mt-3">
              <p v-if="resultError" class="text-danger small mb-0">{{ resultError }}</p>
              <p v-else-if="!result" class="small text-secondary mb-0">{{ resultLoading ? '계산 중...' : '목표를 정하면 계산해요.' }}</p>
              <template v-else>
                <div class="d-flex justify-content-between align-items-end">
                  <span class="fw-semibold">{{ base.days }}일간 예상 절약액</span>
                  <span class="fs-4 fw-bold text-positive" data-test="saving">{{ won(result.saving) }}</span>
                </div>
                <p class="small mb-2">
                  <span class="badge text-bg-light">{{ observedLabel }}</span> {{ won(result.base_cost) }}
                  → <span class="badge badge-primary-soft">예상</span> {{ won(result.expected_cost) }}
                  <template v-if="result.saving"> ({{ percent(result.saving_rate) }} 감소)</template>
                </p>
                <div class="d-flex gap-3 small">
                  <span>30일 환산 <strong>{{ won(result.monthly_saving) }}</strong></span>
                  <span>1년 환산 <strong>{{ won(result.yearly_saving) }}</strong></span>
                </div>
                <p class="small text-secondary mb-0 mt-2"><i class="bi bi-info-circle me-1"></i>{{ result.rule_text }} · {{ result.assumption }} 환산 금액도 예상값이에요.</p>
              </template>
            </div>
            <button v-if="result && !creating" type="button" class="btn btn-moi w-100 mt-3" data-test="open-create" @click="openCreate">
              이 목표로 챌린지 만들기 <i class="bi bi-arrow-right"></i>
            </button>
            <ChallengeCreatePanel v-if="creating" :request="creating" :rule-text="result?.rule_text || ''" @close="creating = null" />
          </template>
        </div></div>
      </div>
    </div>

    <h6 class="fw-bold mt-4 mb-2">{{ category?.name }} 챌린지에 함께하기</h6>
    <div v-if="joinable.length" class="row g-3">
      <div v-for="c in joinable" :key="c.id" class="col-md-4"><ChallengeCard :challenge="c" /></div>
    </div>
    <EmptyState v-else icon="bi-flag" message="지금 참여할 수 있는 이 카테고리 챌린지가 없어요.">
      <RouterLink to="/challenges/new" class="btn btn-sm btn-moi">직접 만들어 보기</RouterLink>
    </EmptyState>
    <DataSource :sources="[base.baseline.source === 'quick' ? '직접 입력한 값' : '내 가계부',
                           ...(base.comparison.available ? [base.comparison.source] : [])]" />
  </template>
</template>

<style scoped>
.sum { background: #f5f7fa; border-radius: 12px; padding: 1rem; }
.rules .btn { white-space: normal; }
.active-rule { background: var(--moi-primary-soft); }
</style>
