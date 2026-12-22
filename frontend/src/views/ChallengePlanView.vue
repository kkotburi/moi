<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { fetchCategories } from '@/api/ledger'
import { fetchChallenges, previewRule } from '@/api/challenges'
import PageHeader from '@/components/PageHeader.vue'
import PeriodPicker from '@/components/PeriodPicker.vue'
import ChallengeCard from '@/components/ChallengeCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import DataSource from '@/components/DataSource.vue'
import ChallengeCreatePanel from '@/components/ChallengeCreatePanel.vue'
import { addDays, percent, today, won } from '@/utils/format'
import { isEssential, isReducible } from '@/utils/categories'
import { useLoader } from '@/composables/useLoader'

// 카테고리에 규칙 하나를 정하면 예상 절약액을 서버가 계산합니다. (금액 계산은 화면에서 하지 않음)
// 카테고리를 여러 개 고르면 지출을 합쳐 목표 하나로 계산만 하고, 챌린지는 카테고리가 하나일 때만 만듭니다.
const RULES = [
  { type: 'max_unit_price', label: '한 번에 쓰는 돈 정하기', unit: '원', hint: '비싼 것을 더 싼 것으로 바꾸기' },
  { type: 'max_count', label: '하루에 사는 횟수 정하기', unit: '회', hint: '사는 횟수를 줄이기 (0회는 아예 안 사는 날)' },
  { type: 'max_daily_amount', label: '하루에 쓰는 돈 정하기', unit: '원', hint: '하루 합계가 정한 돈을 넘지 않게' },
]
const PREVIEW_DELAY = 300

const route = useRoute()
const auth = useAuthStore()
// AI 추천의 '시뮬레이션에서 조정'으로 오면 추천과 같은 기간·규칙·목표로 시작
const isDate = (v) => /^\d{4}-\d{2}-\d{2}$/.test(v || '')
const hasPeriod = isDate(route.query.start) && isDate(route.query.end)
const period = reactive(hasPeriod ? { start: route.query.start, end: route.query.end } : { start: addDays(today(), -29), end: today() })
const categories = ref([]) // 규칙으로 계산할 수 있는 카테고리
const fixedCategories = ref([]) // 내가 정한 고정비(기본 주거·공과금·통신·보험·구독)와 의료·병원: 칩은 보이되 누르면 안내만
const fixedNotice = ref(null) // 누른 잠금 카테고리
const picked = ref([]) // 누른 카테고리. 비어 있으면 전체 (처음 상태)
const isAll = computed(() => !picked.value.length)
// 계산할 카테고리 (화면 순서). 전체는 줄일 수 있는 카테고리 모두
const categoryIds = computed(() => categories.value.map((c) => c.id).filter((id) => isAll.value || picked.value.includes(id)))
const mode = ref('ledger') // 'ledger' 내역 기반 | 'quick' 간편 입력
const quick = reactive({ daily_count: 1, unit_price: 5000 })
const presetType = RULES.some((r) => r.type === route.query.rule_type) ? route.query.rule_type : ''
const ruleType = ref(presetType)
const ruleValue = ref(presetType && route.query.rule_value !== undefined ? Number(route.query.rule_value) : null)

const several = computed(() => categoryIds.value.length > 1)
// 서버가 '생필품 외 8개'로 부르는 이름을 전체일 때는 '전체'로 보여 줌
const named = (text) => (several.value && isAll.value && base.value?.category_label ? text.replace(base.value.category_label, '전체') : text)

const base = ref(null) // 기준 데이터·선택 범위·비교 (규칙 없이 받은 응답)
const result = ref(null)
const stale = ref(false) // 목표를 바꿔 다시 계산하는 중: 지난 결과를 흐리게 남겨 화면 높이가 흔들리지 않게 하고, 만들기는 막음
const joinableAll = ref([]) // 이 카테고리의 모집 중 챌린지 (멤버 많은 순)
const creating = ref(null) // 챌린지 만들기를 연 때의 요청 본문 (규칙이 바뀌면 닫음)

const { error: categoryError, run: runCategories } = useLoader('카테고리를 불러오지 못했어요.')
const { loading: baseLoading, error: baseError, run: runBase } = useLoader('기준 지출을 계산하지 못했어요.')
const { loading: resultLoading, error: resultError, run: runResult } = useLoader('예상 절약액을 계산하지 못했어요.')
const { run: runJoinable } = useLoader()

// 간편 입력이 비었거나 범위를 벗어나면 계산하지 않고 그 칸 아래에 알림 (아래 결과는 흐리게 남김)
const between = (n, min, max) => typeof n === 'number' && n >= min && n <= max
const quickCountOk = computed(() => between(quick.daily_count, 0.1, 20))
const quickPriceOk = computed(() => between(quick.unit_price, 100, 1000000) && Number.isInteger(quick.unit_price))
const quickWrong = computed(() => mode.value === 'quick' && !(quickCountOk.value && quickPriceOk.value))
const blocked = computed(() => quickWrong.value || !!baseError.value) // 지금 조건과 맞지 않는 앞 결과라 누르지 못하게
const outdated = computed(() => stale.value || baseLoading.value || blocked.value)

const ranges = computed(() => base.value?.ranges || {})
const range = computed(() => ranges.value[ruleType.value])
const observedLabel = computed(() => (base.value?.baseline.source === 'quick' ? '입력값' : '내 기록'))
// 하루 1건이 안 되면 '하루 0.77건'보다 '주 5.4건'이 와닿음
const frequencyText = computed(() => {
  const daily = Number(base.value?.baseline.daily_count) || 0
  if (daily > 0 && daily < 1) return `주 ${Math.round(daily * 7 * 10) / 10}건`
  return `하루 ${daily}건`
})
const showMonthly = computed(() => base.value?.days !== 30) // 30일이면 '한 달로 치면'이 같은 숫자
const currentRule = computed(() => RULES.find((r) => r.type === ruleType.value))
const valueText = computed(() =>
  currentRule.value?.unit === '회'
    ? (ruleValue.value === 0 ? '결제 없는 날' : `하루 ${ruleValue.value}회`)
    : won(ruleValue.value),
)
// 목표 옆에 '지금은 얼마인지'를 같은 단위로 보여 줌
const currentLevelText = computed(() => {
  const b = base.value?.baseline
  if (!b) return ''
  if (ruleType.value === 'max_unit_price') return b.unit_price === null ? '' : `결제 1건 평균 ${won(b.unit_price)}`
  if (ruleType.value === 'max_count') return frequencyText.value
  // 하루에 쓰는 돈은 쓴 날에 적용되므로 '결제한 날' 평균으로 (안 쓴 날까지 나누면 목표보다 작게 보임)
  if (ruleType.value === 'max_daily_amount') return `결제한 날 평균 ${won(Math.round(b.base_cost / Math.max(1, b.active_days || base.value.days) / 100) * 100)}`
  return ''
})
// 목표 문장: '결제 1건 3,000원 이하', '하루 결제 1회 이하', '매일 결제 없는 날'
const noPayment = computed(() => ruleType.value === 'max_count' && ruleValue.value === 0)
const goalPrefix = computed(() => (noPayment.value ? '매일' : {
  max_unit_price: '결제 1건', max_count: '하루 결제', max_daily_amount: '하루 지출',
}[ruleType.value] || ''))
const goalValueText = computed(() => (ruleType.value === 'max_count' && !noPayment.value ? `${ruleValue.value}회` : valueText.value))
const goalSuffix = computed(() => (noPayment.value ? '' : '이하'))

// 시뮬레이션한 목표와 비슷한 챌린지부터: 같은 규칙 → 목표 값이 가까운 순 → 멤버 많은 순 (이미 참여한 것은 뺌)
const joinable = computed(() => {
  const target = Number(ruleValue.value) || 0
  const score = (c) => (c.rule_type === ruleType.value ? Math.abs((c.rule_value ?? 0) - target) : Infinity)
  return joinableAll.value
    .filter((c) => !c.is_member)
    .map((c, i) => ({ c, i, s: score(c) }))
    .sort((a, b) => (a.s === b.s ? a.i - b.i : a.s - b.s))
    .slice(0, 3)
    .map(({ c }) => c)
})

function requestBody(withRule) {
  const target = several.value ? { categories: [...categoryIds.value] } : { category: categoryIds.value[0] }
  const body = { ...target, start: period.start, end: period.end }
  if (mode.value === 'quick') {
    body.quick = { daily_count: Number(quick.daily_count).toFixed(1), unit_price: Number(quick.unit_price) }
  }
  if (withRule) Object.assign(body, { rule_type: ruleType.value, rule_value: ruleValue.value })
  return body
}

// 기간·카테고리·입력 방식이 바뀌면 처음부터: 기준 데이터와 범위 → 규칙 고르기 → 결과
async function loadBase() {
  if (!categoryIds.value.length) return
  clearTimeout(timer)
  stale.value = true
  creating.value = null
  if (quickWrong.value) return
  const res = await runBase(() => previewRule(requestBody(false)))
  if (!res) return // 실패하면 앞 결과를 흐리게 남기고 오류를 알림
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
  if (!ruleType.value) {
    result.value = null
    return
  }
  const r = range.value
  const fits = ruleValue.value !== null && ruleValue.value >= r.min && ruleValue.value <= r.max && (ruleValue.value - r.min) % r.step === 0
  if (!fits) ruleValue.value = middle(r)
  loadResult()
}

async function loadResult() {
  if (!ruleType.value || !range.value?.available) return
  const res = await runResult(() => previewRule(requestBody(true)))
  if (!res) return
  result.value = res.data.result
  stale.value = false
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
  clearTimeout(timer)
  stale.value = true
  creating.value = null
  ruleValue.value = middle(range.value)
  loadResult()
}

function openCreate() {
  creating.value = requestBody(true)
}

function onSlide() {
  stale.value = true // 지금 값과 맞지 않는 결과
  creating.value = null
  schedule()
}

// 숫자 칸에 직접 쓴 값은 범위 안, 단위(step)에 맞게 고친 뒤 계산
function onTyped(event) {
  const r = range.value
  if (!r) return
  const n = event.target.value === '' ? NaN : Number(event.target.value)
  const snapped = Number.isFinite(n) ? r.min + Math.round((n - r.min) / r.step) * r.step : middle(r)
  ruleValue.value = Math.min(r.max, Math.max(r.min, snapped))
  event.target.value = ruleValue.value // 고친 값이 같아도 칸에 보이게
  onSlide()
}

function pickAll() {
  fixedNotice.value = null
  picked.value = []
}

// 전체에서 누르면 그 카테고리만, 그다음부터는 누를 때마다 넣고 뺌. 모두 빼거나 모두 넣으면 다시 전체
function chooseCategory(c) {
  fixedNotice.value = null
  if (mode.value === 'quick') {
    picked.value = [c.id]
    return
  }
  const ids = picked.value.includes(c.id) ? picked.value.filter((id) => id !== c.id) : [...picked.value, c.id]
  picked.value = ids.length === categories.value.length ? [] : ids
}

// 간편 입력은 한 카테고리의 횟수·금액을 적는 것이라 하나만 고름 (전체였으면 카페·간식)
function useQuick() {
  if (several.value) {
    const cafe = categories.value.find((c) => c.code === 'cafe')
    picked.value = [isAll.value && cafe ? cafe.id : categoryIds.value[0]]
  }
  mode.value = 'quick'
}

async function loadJoinable() {
  if (several.value) return // 챌린지는 카테고리가 하나라 비슷한 것을 고를 수 없음
  const res = await runJoinable(() => fetchChallenges({ category: categoryIds.value[0], recruiting: true, ordering: 'members' }))
  joinableAll.value = res ? res.data.results : []
}

async function loadCategories() {
  const res = await runCategories(() => fetchCategories())
  if (!res) return
  // 고정비는 결제 습관 규칙으로 줄지 않아 고를 수 없음 (칩을 누르면 안내만, 12/19 회의 4번).
  // 어떤 카테고리가 고정비인지는 가계부에서 내가 정함 (12/20 결정)
  // 의료·병원(줄이지 않는 지출)도 같은 자리에 잠금 칩으로 둠
  categories.value = res.data.filter((c) => isReducible(c.code, auth.user))
  fixedCategories.value = res.data.filter((c) => !isReducible(c.code, auth.user))
  const wanted = route.query.category
  const fixedWanted = fixedCategories.value.find((c) => String(c.id) === wanted || c.code === wanted)
  if (fixedWanted) fixedNotice.value = fixedWanted
  const found = categories.value.find((c) => String(c.id) === wanted || c.code === wanted)
  if (found) picked.value = [found.id] // 분석·AI 추천에서 카테고리를 정해 온 경우. 아니면 전체
}

let quickTimer = null
watch(() => [period.start, period.end, categoryIds.value.join(), mode.value], (now, old) => {
  // 카테고리가 바뀌면 앞 카테고리에서 정한 목표 값(예: 카페 3,600원)을 쓰지 않고 새 범위의 가운데 값으로
  if (old?.[2] && now[2] !== old[2]) ruleValue.value = null
  loadBase()
})
watch(() => [quick.daily_count, quick.unit_price], () => {
  if (mode.value !== 'quick') return
  clearTimeout(quickTimer)
  quickTimer = setTimeout(loadBase, PREVIEW_DELAY)
})
onBeforeUnmount(() => clearTimeout(quickTimer))
loadCategories()
</script>

<template>
  <PageHeader title="시뮬레이션" icon="bi-calculator"
              subtitle="카테고리와 규칙을 정하면 얼마를 아낄 수 있는지 계산해요" />

  <p v-if="categoryError" class="text-danger small">{{ categoryError }}</p>

  <div class="card mb-3"><div class="card-body">
    <div class="d-flex flex-wrap justify-content-between gap-2 mb-3">
      <PeriodPicker v-model:start="period.start" v-model:end="period.end" />
      <div class="btn-group btn-group-sm" role="group" aria-label="입력 방식">
        <button type="button" class="btn" :class="mode === 'ledger' ? 'btn-moi' : 'btn-outline-secondary'" @click="mode = 'ledger'">내 가계부 기준</button>
        <button type="button" class="btn" :class="mode === 'quick' ? 'btn-moi' : 'btn-outline-secondary'" data-test="mode-quick" @click="useQuick">간편 입력</button>
      </div>
    </div>
    <div class="chips">
      <button v-if="mode === 'ledger' && categories.length > 1" type="button" class="chip" :class="{ active: isAll }" :aria-pressed="isAll"
              data-test="pick-all" @click="pickAll">전체</button>
      <button v-for="c in categories" :key="c.id" type="button" class="chip" :class="{ active: picked.includes(c.id) }"
              :aria-pressed="picked.includes(c.id)" @click="chooseCategory(c)">{{ c.name }}</button>
      <button v-for="c in fixedCategories" :key="c.id" type="button" class="chip chip-fixed" :class="{ active: fixedNotice?.id === c.id }"
              :data-test="`fixed-${c.code}`" @click="fixedNotice = c">
        <i class="bi bi-lock me-1"></i>{{ c.name }}
      </button>
    </div>
    <p v-if="several" class="small text-secondary mt-2 mb-0" data-test="several-note">
      <template v-if="isAll">모든 카테고리의 지출을 합쳐 목표 하나로 계산해요.<template v-if="fixedCategories.length"> 자물쇠가 있는 카테고리는 빠져요.</template></template>
      <template v-else>고른 카테고리 {{ categoryIds.length }}개의 지출을 합쳐 목표 하나로 계산해요.</template>
    </p>
    <div v-if="fixedNotice" class="alert alert-secondary small py-2 mt-2 mb-0" role="status" data-test="fixed-cost-note">
      <template v-if="isEssential(fixedNotice.code)">
        <i class="bi bi-info-circle me-1"></i><strong>{{ fixedNotice.name }}</strong>처럼 꼭 필요한 지출은 아낄 대상으로 보지 않아서, 절약 규칙으로 계산하지 않아요.
      </template>
      <template v-else>
        <i class="bi bi-info-circle me-1"></i><strong>{{ fixedNotice.name }}</strong>은 고정비로 정한 카테고리예요. 고정비는 요금제·계약을 바꿔야 줄어서, 결제 습관 규칙으로는 계산하지 않아요.
        <RouterLink to="/ledger" class="ms-1" data-test="fixed-setting-link">가계부에서 고정비 바꾸기</RouterLink>
      </template>
    </div>
    <div v-if="mode === 'quick'" class="row g-2 mt-2">
      <div class="col-sm-6">
        <label class="form-label" for="quick-count">하루 평균 결제 횟수</label>
        <div class="input-group input-group-sm">
          <input id="quick-count" v-model.number="quick.daily_count" type="number" min="0.1" max="20" step="0.1" class="form-control" :class="{ 'is-invalid': !quickCountOk }" aria-describedby="quick-count-hint" />
          <span class="input-group-text">회</span>
        </div>
        <div id="quick-count-hint" class="small" :class="quickCountOk ? 'text-secondary' : 'text-danger'" data-test="quick-count-hint">0.1~20회 사이로 입력해 주세요.</div>
      </div>
      <div class="col-sm-6">
        <label class="form-label" for="quick-price">결제 1건 평균 금액</label>
        <div class="input-group input-group-sm">
          <input id="quick-price" v-model.number="quick.unit_price" type="number" min="100" max="1000000" step="100" class="form-control" :class="{ 'is-invalid': !quickPriceOk }" aria-describedby="quick-price-hint" />
          <span class="input-group-text">원</span>
        </div>
        <div id="quick-price-hint" class="small" :class="quickPriceOk ? 'text-secondary' : 'text-danger'" data-test="quick-price-hint">100~1,000,000원 사이로 입력해 주세요.</div>
      </div>
    </div>
  </div></div>

  <p v-if="baseError" class="text-danger small">{{ baseError }}</p>
  <p v-else-if="baseLoading && !base" class="small text-secondary">기준 지출을 계산하는 중...</p>

  <div v-if="base" :class="{ blocked }" :inert="blocked || undefined" data-test="simulation">
    <div class="row g-3">
      <div class="col-lg-5">
        <div class="card h-100"><div class="card-body">
          <div class="d-flex justify-content-between align-items-center mb-2">
            <h6 class="fw-bold mb-0">{{ base.category?.name || named(base.category_label) }} 소비 진단</h6>
            <span class="badge text-bg-light">{{ observedLabel }} · {{ base.days }}일</span>
          </div>
          <p class="small text-secondary mb-3">{{ base.start }} ~ {{ base.end }} · {{ named(base.baseline.basis_label) }}</p>
          <div class="stat-label">이 기간 지출</div>
          <div class="stat-value mb-3" data-test="base-cost">{{ won(base.baseline.base_cost) }}</div>
          <dl class="row small mb-0">
            <dt class="col-6 text-secondary fw-normal">결제 건수</dt><dd class="col-6 text-end">{{ base.baseline.count }}건</dd>
            <dt class="col-6 text-secondary fw-normal">결제 빈도</dt><dd class="col-6 text-end" data-test="frequency">{{ frequencyText }}</dd>
            <dt class="col-6 text-secondary fw-normal">결제 1건 평균</dt>
            <dd class="col-6 text-end">{{ base.baseline.unit_price === null ? '계산 불가' : won(base.baseline.unit_price) }}</dd>
          </dl>
          <!-- 비교할 통계가 있을 때만 -->
          <template v-if="base.comparison.available">
            <hr />
            <div class="small" data-test="comparison">
              <div class="fw-semibold mb-1">같은 {{ base.comparison.household_size }}인 가구와 비교</div>
              <div class="d-flex justify-content-between"><span>나 (한 달로 치면)</span><span>{{ won(base.comparison.my_monthly) }}</span></div>
              <div class="d-flex justify-content-between"><span>{{ base.comparison.household_size }}인 가구 월평균</span><span>{{ won(base.comparison.average) }}</span></div>
              <p class="text-secondary mb-0 mt-1">{{ base.comparison.source }} {{ base.comparison.year }}년 · 평균은 개인값이 아니에요</p>
            </div>
          </template>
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
            <button v-if="mode === 'ledger'" type="button" class="btn btn-sm btn-moi" @click="useQuick">간편 입력으로 계산하기</button>
          </EmptyState>

          <template v-else>
            <div class="goal">
              <div class="d-flex flex-wrap justify-content-between align-items-baseline gap-1 mb-1">
                <span class="fw-semibold">목표</span>
                <span v-if="currentLevelText" class="small text-secondary" data-test="current-level">지금 {{ currentLevelText }}</span>
              </div>
              <p class="goal-sentence mb-2">
                {{ goalPrefix }} <strong class="text-moi" data-test="rule-value">{{ goalValueText }}</strong> {{ goalSuffix }}
              </p>
              <div class="goal-control">
              <p v-if="range.min === range.max" class="small text-secondary mb-0" data-test="single-value">
                이미 적게 쓰고 있어서 더 줄일 수 있는 목표는 이것 하나예요. 다른 규칙도 골라 보세요.
              </p>
              <template v-else>
              <div class="d-flex align-items-center gap-2">
                <input v-model.number="ruleValue" type="range" class="form-range flex-grow-1" :min="range.min" :max="range.max" :step="range.step"
                       :aria-label="currentRule.label" @input="onSlide" />
                <div class="input-group input-group-sm goal-input">
                  <input :value="ruleValue" type="number" class="form-control text-end" :min="range.min" :max="range.max" :step="range.step"
                         :aria-label="`${currentRule.label} 직접 입력`" data-test="rule-input" @change="onTyped" />
                  <span class="input-group-text">{{ currentRule.unit }}</span>
                </div>
              </div>
              <div class="d-flex justify-content-between small text-secondary">
                <span>{{ currentRule.unit === '회' ? `${range.min}회` : won(range.min) }}</span>
                <span>{{ currentRule.unit === '회' ? `${range.max}회` : won(range.max) }}</span>
              </div>
              </template>
              </div>
            </div>

            <div class="sum mt-3" :class="{ outdated }" :aria-busy="outdated" data-test="sum">
              <p v-if="resultError" class="text-danger small mb-0">{{ resultError }}</p>
              <p v-else-if="!result" class="small text-secondary mb-0">{{ outdated || resultLoading ? '계산 중...' : '목표를 정하면 계산해요.' }}</p>
              <template v-else>
                <div class="d-flex justify-content-between align-items-end">
                  <span class="fw-semibold">{{ base.days }}일간 예상 절약액</span>
                  <span class="fs-4 fw-bold text-positive" data-test="saving">{{ won(result.saving) }}</span>
                </div>
                <p class="small mb-2">
                  지금 {{ won(result.base_cost) }} → 목표대로면 <strong>{{ won(result.expected_cost) }}</strong>
                  <template v-if="result.saving"> ({{ percent(result.saving_rate) }} 감소)</template>
                </p>
                <!-- 줄인 결제를 대신하는 비용 (외식 → 집밥 등). 목표대로면 금액에 이미 들어 있음 -->
                <p v-if="result.substitute" class="small text-secondary mb-2" data-test="substitute">
                  {{ result.substitute.label }} {{ result.substitute.count }}번 × {{ several ? '평균 약 ' : '' }}{{ won(result.substitute.unit_cost) }}
                  = {{ won(result.substitute.cost) }}을 대신 쓴다고 보고 포함했어요.
                </p>
                <div class="d-flex gap-3 small">
                  <span v-if="showMonthly" data-test="monthly">한 달로 치면 약 <strong>{{ won(result.monthly_saving) }}</strong></span>
                  <span data-test="yearly">1년으로 치면 약 <strong>{{ won(result.yearly_saving) }}</strong></span>
                </div>
                <details class="small text-secondary mt-2">
                  <summary>어떻게 계산했나요?</summary>
                  <p class="mb-0 mt-1">{{ named(result.rule_text) }} · {{ result.assumption }} {{ showMonthly ? '한 달·1년' : '1년' }} 금액은 기간을 늘려 잡은 어림값이에요.</p>
                </details>
              </template>
            </div>
            <p v-if="several" class="small text-secondary text-center mt-3 mb-0" data-test="several-no-create">
              챌린지는 카테고리 하나로 만들어요. 하나만 고르면 이 자리에서 만들 수 있어요.
            </p>
            <button v-else-if="!creating" type="button" class="btn btn-moi w-100 mt-3" data-test="open-create" :disabled="!result || outdated || !!resultError" @click="openCreate">
              이 목표로 챌린지 만들기 <i class="bi bi-arrow-right"></i>
            </button>
            <ChallengeCreatePanel v-if="creating && !several" :request="creating" :rule-text="result?.rule_text || ''" @close="creating = null" />
            <p class="small text-center mt-2 mb-0">
              <RouterLink to="/challenges/recommend" class="link-secondary"><i class="bi bi-stars me-1"></i>다른 규칙도 AI에게 추천받기</RouterLink>
            </p>
          </template>
        </div></div>
      </div>
    </div>

    <template v-if="!several">
      <h6 class="fw-bold mt-4 mb-2" data-test="joinable-title">함께할 수 있는 챌린지</h6>
      <div v-if="joinable.length" class="row g-3">
        <div v-for="c in joinable" :key="c.id" class="col-md-4"><ChallengeCard :challenge="c" /></div>
      </div>
      <EmptyState v-else icon="bi-flag" message="지금 참여할 수 있는 이 카테고리 챌린지가 없어요.">
        <RouterLink to="/challenges/new" class="btn btn-sm btn-moi">직접 만들어 보기</RouterLink>
      </EmptyState>
    </template>
    <!-- 공공 통계를 함께 쓸 때만 출처를 밝힘 -->
    <DataSource v-if="base.comparison.available"
                :sources="[base.baseline.source === 'quick' ? '직접 입력한 값' : '내 가계부', base.comparison.source]" />
  </div>
</template>

<style scoped>
.sum { background: #f5f7fa; border-radius: 12px; padding: 1rem; min-height: 147px; } /* 계산 중에도 같은 높이 */
.sum > * { transition: opacity .15s; }
.sum.outdated > * { opacity: .45; }
.blocked { opacity: .5; }
.goal-control { min-height: 55px; } /* 슬라이더 대신 안내 문장이 나와도 같은 높이 */
.rules .btn { white-space: normal; }
.active-rule { background: var(--moi-primary-soft); }
.goal { background: #fff; border: 1px solid var(--moi-border); border-radius: 12px; padding: 0.9rem 1rem; }
.goal-sentence { font-size: 1.05rem; }
.goal-sentence strong { font-size: 1.35rem; }
.goal-input { width: 9.5rem; flex-shrink: 0; }
.chip-fixed { color: var(--moi-text-sub); border-style: dashed; }
details summary { cursor: pointer; }
</style>
