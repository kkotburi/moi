<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { fetchCategories } from '@/api/ledger'
import { compareRules, fetchChallenges, previewRule } from '@/api/challenges'
import PageHeader from '@/components/PageHeader.vue'
import PeriodPicker from '@/components/PeriodPicker.vue'
import ChallengeCard from '@/components/ChallengeCard.vue'
import EmptyState from '@/components/EmptyState.vue'
import DataSource from '@/components/DataSource.vue'
import ChallengeCreatePanel from '@/components/ChallengeCreatePanel.vue'
import SimulationDiagnosis from '@/components/SimulationDiagnosis.vue'
import SimulationCompare from '@/components/SimulationCompare.vue'
import SimulationGoal from '@/components/SimulationGoal.vue'
import SimulationResult from '@/components/SimulationResult.vue'
import SimulationTips from '@/components/SimulationTips.vue'
import { addDays, today } from '@/utils/format'
import { MAX_SUBSTITUTE_COST, RULES, middleOf } from '@/utils/simulation'
import { isEssential, isReducible } from '@/utils/categories'
import { useLoader } from '@/composables/useLoader'

// 카테고리에 규칙 하나를 정하면 예상 절약액을 서버가 계산합니다. (금액 계산은 화면에서 하지 않음)
// 카테고리를 여러 개 고르면 지출을 합쳐 목표 하나로 계산만 하고, 챌린지는 카테고리가 하나일 때만 만듭니다.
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

// 줄인 결제를 무엇으로 대신할지: 서비스 기본값 / 직접 입력(카테고리가 하나일 때만) / 대신하지 않음
const subMode = ref('default')
const subCost = ref(1000)
const subWrong = computed(() => subMode.value === 'custom'
  && !(Number.isInteger(subCost.value) && subCost.value >= 0 && subCost.value <= MAX_SUBSTITUTE_COST))
const subBlocks = computed(() => subWrong.value && ruleType.value !== 'max_unit_price') // 한 번에 쓰는 돈 규칙에는 쓰지 않는 값

const several = computed(() => categoryIds.value.length > 1)
// 서버가 '생필품 외 8개'로 부르는 이름을 전체일 때는 '전체'로 보여 줌
const named = (text) => (several.value && isAll.value && base.value?.category_label ? text.replace(base.value.category_label, '전체') : text)

const base = ref(null) // 기준 데이터·선택 범위·비교 (규칙 없이 받은 응답)
const result = ref(null)
const stale = ref(false) // 목표를 바꿔 다시 계산하는 중: 지난 결과를 흐리게 남겨 화면 높이가 흔들리지 않게 하고, 만들기는 막음
const ways = ref([]) // 비교할 절약 방법 (서버가 계산한 후보)
const joinableAll = ref([]) // 이 카테고리의 모집 중 챌린지 (멤버 많은 순)
const creating = ref(null) // 챌린지 만들기를 연 때의 요청 본문 (규칙이 바뀌면 닫음)

const { error: categoryError, run: runCategories } = useLoader('카테고리를 불러오지 못했어요.')
const { loading: baseLoading, error: baseError, run: runBase } = useLoader('기준 지출을 계산하지 못했어요.')
const { loading: resultLoading, error: resultError, run: runResult } = useLoader('예상 절약액을 계산하지 못했어요.')
const { loading: waysLoading, error: waysError, run: runWays } = useLoader('절약 방법을 비교하지 못했어요.')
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
const canCreate = computed(() => !!result.value && result.value.saving > 0 && !outdated.value && !resultError.value)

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
  if (withRule) {
    Object.assign(body, { rule_type: ruleType.value, rule_value: ruleValue.value })
    if (ruleType.value !== 'max_unit_price') Object.assign(body, substituteBody())
  }
  return body
}

function substituteBody() {
  if (subMode.value === 'default') return {}
  return { substitute_options: subMode.value === 'custom' ? { mode: 'custom', unit_cost: subCost.value } : { mode: 'none' } }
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
  loadWays()
  loadJoinable()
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
  if (!fits) ruleValue.value = middleOf(r)
  loadResult()
}

async function loadResult() {
  if (!ruleType.value || !range.value?.available || subBlocks.value) return
  const sent = requestBody(true)
  const res = await runResult(() => previewRule(sent))
  // 기다리는 사이 목표나 조건을 바꿨으면 버림 (곧 새로 계산함). 지금 입력과 맞는 결과로만 챌린지를 만들게 함
  if (!res || JSON.stringify(sent) !== JSON.stringify(requestBody(true))) return
  result.value = res.data.result
  stale.value = false
}

async function loadWays() {
  if (!ruleType.value) {
    ways.value = []
    return
  }
  if (subWrong.value) return
  const res = await runWays(() => compareRules({ ...requestBody(false), ...substituteBody() }))
  if (res) ways.value = res.data.candidates
}

let timer = null
function schedule() {
  clearTimeout(timer)
  timer = setTimeout(loadResult, PREVIEW_DELAY)
}
onBeforeUnmount(() => clearTimeout(timer))

// 목표를 바꾸면 지난 결과는 흐리게 두고 다시 계산
function markStale() {
  clearTimeout(timer)
  stale.value = true
  creating.value = null
}

function chooseRule(type) {
  if (!ranges.value[type]?.available || ruleType.value === type) return
  markStale()
  ruleType.value = type
  ruleValue.value = middleOf(range.value)
  loadResult()
}

function pickWay(way) {
  if (ruleType.value === way.rule_type && ruleValue.value === way.rule_value) return
  markStale()
  ruleType.value = way.rule_type
  ruleValue.value = way.rule_value
  loadResult()
}

function openCreate() {
  creating.value = requestBody(true)
}

function changeValue(value) {
  markStale()
  ruleValue.value = value
  schedule()
}

function changeSubMode(mode) {
  if (mode === 'custom') subCost.value = base.value.substitute_defaults?.[0]?.unit_cost ?? 1000
  subMode.value = mode
  markStale()
  loadResult()
  loadWays()
}

let subTimer = null
function changeSubCost(cost) {
  subCost.value = cost
  markStale()
  clearTimeout(subTimer)
  subTimer = setTimeout(() => { loadResult(); loadWays() }, PREVIEW_DELAY)
}
onBeforeUnmount(() => clearTimeout(subTimer))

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
  if (old?.[2] && now[2] !== old[2]) {
    ruleValue.value = null
    subMode.value = 'default' // 대신하는 것이 카테고리마다 달라 처음으로
    clearTimeout(subTimer)
  }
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

  <p v-if="baseError" class="text-danger small" role="alert">
    {{ baseError }} <button type="button" class="btn btn-link btn-sm p-0 align-baseline" data-test="retry-base" @click="loadBase">다시 불러오기</button>
  </p>
  <p v-else-if="baseLoading && !base" class="small text-secondary">기준 지출을 계산하는 중...</p>

  <div v-if="base" :class="{ blocked }" :inert="blocked || undefined" data-test="simulation">
    <div class="row g-3">
      <div class="col-lg-5">
        <SimulationDiagnosis :base="base" :title="base.category?.name || named(base.category_label)" :basis="named(base.baseline.basis_label)"
                             @quick="useQuick" />
      </div>
      <div class="col-lg-7">
        <EmptyState v-if="!ruleType" class="h-100" icon="bi-sliders" :message="ranges.max_count?.reason || '고를 수 있는 규칙이 없어요.'">
          <button v-if="mode === 'ledger'" type="button" class="btn btn-sm btn-moi" @click="useQuick">간편 입력으로 계산하기</button>
        </EmptyState>
        <SimulationCompare v-else :candidates="ways" :days="base.days" :type="ruleType" :value="ruleValue"
                           :loading="waysLoading || baseLoading" :error="waysError" @pick="pickWay" @retry="loadWays" />
      </div>

      <template v-if="ruleType">
        <div class="col-lg-5">
          <SimulationGoal :base="base" :type="ruleType" :value="ruleValue" :several="several" :sub-mode="subMode" :sub-cost="subCost" :sub-wrong="subWrong"
                          @rule="chooseRule" @value="changeValue" @sub-mode="changeSubMode" @sub-cost="changeSubCost" />
        </div>
        <div class="col-lg-7">
          <div class="card h-100"><div class="card-body">
            <h6 class="fw-bold mb-3">이만큼 달라져요</h6>
            <SimulationResult :result="result" :days="base.days" :rule-text="named(result?.rule_text || '')" :several="several"
                              :outdated="outdated || resultLoading" :error="resultError" :low-quality="base.data_quality?.level === 'low'" @retry="loadResult" />
            <p v-if="several" class="small text-secondary text-center mt-3 mb-0" data-test="several-no-create">
              챌린지는 카테고리 하나로 만들어요. 하나만 고르면 이 자리에서 만들 수 있어요.
            </p>
            <button v-else-if="!creating" type="button" class="btn btn-moi w-100 mt-3" data-test="open-create" :disabled="!canCreate" @click="openCreate">
              이 목표로 챌린지 만들기 <i class="bi bi-arrow-right"></i>
            </button>
            <ChallengeCreatePanel v-if="creating && !several" :request="creating" :rule-text="result?.rule_text || ''" @close="creating = null" />
            <p class="small text-center mt-2 mb-0">
              <RouterLink to="/challenges/recommend" class="link-secondary"><i class="bi bi-stars me-1"></i>다른 규칙도 AI에게 추천받기</RouterLink>
            </p>
          </div></div>
        </div>
      </template>
    </div>

    <!-- 1건 금액을 정하는 규칙이 아니면 평소 1건 평균보다 싼 곳을 찾음 -->
    <template v-if="ruleType">
      <p v-if="several" class="small text-secondary mt-3 mb-0" data-test="several-no-tips"><i class="bi bi-shop me-1"></i>카테고리를 하나 고르면 싼 곳을 볼 수 있어요.</p>
      <SimulationTips v-else-if="base.category" :category="base.category" :is-target="ruleType === 'max_unit_price'"
                      :price="(ruleType === 'max_unit_price' && ruleValue) || base.baseline.unit_price" />
    </template>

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
.blocked { opacity: .5; }
.chip-fixed { color: var(--moi-text-sub); border-style: dashed; }
</style>
