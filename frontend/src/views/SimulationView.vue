<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { fetchSummary } from '@/api/ledger'
import { deleteSimulation, fetchSimulations, previewSimulation, saveSimulation } from '@/api/simulations'
import PeriodPicker from '@/components/PeriodPicker.vue'
import EmptyState from '@/components/EmptyState.vue'
import Pagination from '@/components/Pagination.vue'
import { addDays, percent, savingClass, savingText, today, won } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import { isFixedCost } from '@/utils/categories'
import PageHeader from '@/components/PageHeader.vue'
import { useLoader } from '@/composables/useLoader'

// 지난 기간의 실제 지출을 기준으로, 카테고리별로 몇 % 줄이면 얼마를 아낄 수 있는지 계산합니다.
// 입력은 '줄일 비율' 하나뿐이고 목표 금액은 비율에서 정해집니다. (0~100%라서 목표가 실제보다 커지지 않음)
const PREVIEW_DELAY = 400
const period = reactive({ start: addDays(today(), -29), end: today() })
const rows = ref([]) // [{ category, code, name, past, rate }]
const result = ref(null)
const previewed = ref(null) // 지금 보이는 결과를 계산할 때 보낸 요청 (저장할 때 이 값을 그대로 보냄)
const title = ref('')
const error = ref('')
const saveError = ref('')
const calculating = ref(false)
const saving = ref(false)
let version = 0 // 입력이 바뀔 때마다 올림. 바뀌기 전에 보낸 계산의 응답은 버림
let timer = null

const habitRows = computed(() => rows.value.filter((r) => !isFixedCost(r.code)))
const fixedRows = computed(() => rows.value.filter((r) => isFixedCost(r.code)))
const hasTarget = computed(() => rows.value.some((r) => r.rate > 0))
const showMonthly = computed(() => result.value?.days !== 30) // 30일이면 '이 기간'과 같은 숫자
const targetOf = (row) => Math.round(row.past * (1 - row.rate / 100))

// 기간·비율이 바뀌면 보이던 결과는 지금 입력과 맞지 않으므로 지움
function invalidate() {
  version += 1
  clearTimeout(timer)
  result.value = null
  previewed.value = null
  saveError.value = ''
}

const { loading: baseLoading, error: baseError, run: runBase } = useLoader('지난 기간 지출을 불러오지 못했어요.')

async function loadBase() {
  invalidate()
  error.value = ''
  const res = await runBase(() => fetchSummary({ start: period.start, end: period.end }))
  if (res) {
    rows.value = res.data.by_category.map((c) => ({
      category: c.category, code: c.code, name: c.name, past: c.amount, rate: 0,
    }))
  } else if (baseError.value) {
    rows.value = [] // 다른 기간의 금액이 남아 보이지 않게
  }
}

// 줄일 비율은 0~100 정수로 맞춤 (직접 150이나 -10을 쳐도)
function setRate(row, value) {
  const n = Math.round(Number(value))
  row.rate = Number.isFinite(n) ? Math.min(100, Math.max(0, n)) : 0
  invalidate()
  error.value = ''
  if (hasTarget.value) timer = setTimeout(preview, PREVIEW_DELAY) // 입력이 멈추면 자동으로 계산
}
onBeforeUnmount(() => clearTimeout(timer))

function body() {
  return {
    start: period.start,
    end: period.end,
    items: rows.value.filter((r) => r.rate > 0).map((r) => ({ category: r.category, target_amount: targetOf(r) })),
  }
}

async function preview() {
  if (baseLoading.value || !hasTarget.value) return
  invalidate() // 실패해도 이전 결과가 남지 않게 먼저 지움
  const request = body()
  const mine = version
  calculating.value = true
  error.value = ''
  try {
    const { data } = await previewSimulation(request)
    if (mine === version) {
      result.value = data
      previewed.value = request
    }
  } catch (e) {
    if (mine === version) error.value = errorMessage(e, '계산하지 못했어요.')
  } finally {
    if (mine === version) calculating.value = false
  }
}

// 결과의 카테고리로 챌린지 시뮬레이션 열기 (고정비와 '전체'는 규칙 챌린지가 없음)
function challengeLink(item) {
  const row = rows.value.find((r) => r.category === item.category)
  return row && !isFixedCost(row.code) ? { path: '/challenges/plan', query: { category: item.category } } : null
}

// 저장한 시뮬레이션 (서버 페이지 단위)
const savedPage = ref(1)
const saved = ref({ results: [], next: null, previous: null, count: 0 })
const openId = ref(null) // 펼쳐 본 항목
const confirmingId = ref(null) // '정말 삭제?'를 띄운 항목
const removingId = ref(null)
const removeError = ref('')
const { error: savedError, run: runSaved } = useLoader('저장한 시뮬레이션을 불러오지 못했어요.')

async function loadSaved() {
  const res = await runSaved(() => fetchSimulations({ page: savedPage.value }))
  if (res) saved.value = res.data
}

async function save() {
  const name = title.value.trim()
  if (!previewed.value || saving.value || !name) return
  saving.value = true
  saveError.value = ''
  try {
    await saveSimulation({ ...previewed.value, title: name })
    title.value = ''
    if (savedPage.value === 1) await loadSaved()
    else savedPage.value = 1
  } catch (e) {
    saveError.value = errorMessage(e, '저장하지 못했어요.')
  } finally {
    saving.value = false
  }
}

async function remove(sim) {
  if (removingId.value) return
  removingId.value = sim.id
  removeError.value = ''
  try {
    await deleteSimulation(sim.id)
    confirmingId.value = null
    // 이 쪽의 마지막 항목을 지웠으면 앞 쪽으로
    if (saved.value.results.length === 1 && savedPage.value > 1) savedPage.value -= 1
    else await loadSaved()
  } catch (e) {
    removeError.value = errorMessage(e, '삭제하지 못했어요.')
  } finally {
    removingId.value = null
  }
}

watch(() => [period.start, period.end], loadBase, { immediate: true })
watch(savedPage, loadSaved, { immediate: true })
</script>

<template>
  <PageHeader title="절약 시뮬레이션" icon="bi-calculator" subtitle="카테고리별로 몇 % 줄이면 얼마를 아끼는지 계산해요">
    <RouterLink to="/challenges/plan" class="btn btn-outline-secondary"><i class="bi bi-sliders me-1"></i>챌린지 시뮬레이션</RouterLink>
  </PageHeader>

  <div class="card mb-4"><div class="card-body">
    <div class="mb-3"><PeriodPicker v-model:start="period.start" v-model:end="period.end" /></div>
    <p v-if="baseError" class="text-danger small mb-0">{{ baseError }}</p>
    <EmptyState v-else-if="!rows.length && !baseLoading" icon="bi-calculator" message="이 기간에 가계부 기록이 없어요.">
      <RouterLink to="/ledger" class="btn btn-sm btn-moi">가계부 쓰러 가기</RouterLink>
    </EmptyState>
    <template v-else-if="rows.length">
      <ul class="list-unstyled mb-0 sim-rows">
        <li v-for="row in habitRows" :key="row.category" class="sim-row" data-test="sim-row">
          <div class="sim-name">
            <div class="fw-semibold">{{ row.name }}</div>
            <div class="small text-secondary">
              {{ won(row.past) }}<template v-if="row.rate"> → <strong class="text-moi">{{ won(targetOf(row)) }}</strong></template>
            </div>
          </div>
          <div class="input-group input-group-sm sim-rate">
            <input :value="row.rate" type="number" min="0" max="100" step="5" class="form-control text-end"
                   :aria-label="`${row.name} 줄일 비율`" @input="setRate(row, $event.target.value)"
                   @blur="$event.target.value = row.rate" />
            <span class="input-group-text">% 줄이기</span>
          </div>
        </li>
      </ul>
      <details v-if="fixedRows.length" class="mt-2" data-test="fixed-rows">
        <summary class="small text-secondary">고정비 {{ fixedRows.length }}개 (통신·구독) · 요금제·구독을 바꿔야 줄어요</summary>
        <ul class="list-unstyled mb-0 sim-rows">
          <li v-for="row in fixedRows" :key="row.category" class="sim-row" data-test="sim-row">
            <div class="sim-name">
              <div class="fw-semibold">{{ row.name }}</div>
              <div class="small text-secondary">
                {{ won(row.past) }}<template v-if="row.rate"> → <strong class="text-moi">{{ won(targetOf(row)) }}</strong></template>
              </div>
            </div>
            <div class="input-group input-group-sm sim-rate">
              <input :value="row.rate" type="number" min="0" max="100" step="5" class="form-control text-end"
                     :aria-label="`${row.name} 줄일 비율`" @input="setRate(row, $event.target.value)"
                     @blur="$event.target.value = row.rate" />
              <span class="input-group-text">% 줄이기</span>
            </div>
          </li>
        </ul>
      </details>
      <p v-if="error" class="text-danger small mt-2 mb-0">{{ error }}</p>
      <p v-else-if="calculating" class="small text-secondary mt-2 mb-0">계산 중...</p>
      <p v-else-if="!hasTarget" class="small text-secondary mt-2 mb-0" data-test="hint">줄일 비율을 넣으면 바로 계산해요.</p>
    </template>
  </div></div>

  <div v-if="result" class="card mb-4 border-success"><div class="card-body">
    <h6 class="fw-bold">결과 ({{ result.start }} ~ {{ result.end }}, {{ result.days }}일 기준)</h6>
    <div class="row text-center my-3">
      <div class="col"><div class="small text-secondary">이 기간에</div><div class="stat-value saving-stat" :class="savingClass(result.period_saving)">{{ savingText(result.period_saving) }}</div></div>
      <div v-if="showMonthly" class="col" data-test="monthly"><div class="small text-secondary">30일 환산</div><div class="stat-value saving-stat" :class="savingClass(result.monthly_saving)">{{ savingText(result.monthly_saving) }}</div></div>
      <div class="col"><div class="small text-secondary">1년 환산</div><div class="stat-value saving-stat" :class="savingClass(result.yearly_saving)">{{ savingText(result.yearly_saving) }}</div></div>
    </div>
    <ul class="list-group mb-3">
      <li v-for="item in result.items" :key="item.category ?? 'all'" class="list-group-item d-flex flex-wrap justify-content-between align-items-center gap-2">
        <span>{{ item.category_name }}: {{ won(item.past_amount) }} → {{ won(item.target_amount) }}</span>
        <span class="d-flex align-items-center gap-2">
          <span :class="savingClass(item.saving)">
            {{ savingText(item.saving) }}<template v-if="item.saving"> ({{ percent(Math.abs(item.saving_rate)) }})</template>
          </span>
          <RouterLink v-if="challengeLink(item)" :to="challengeLink(item)" class="btn btn-sm btn-outline-success" data-test="to-challenge">
            챌린지로 <i class="bi bi-arrow-right"></i>
          </RouterLink>
        </span>
      </li>
    </ul>
    <form class="d-flex gap-2" @submit.prevent="save">
      <input v-model="title" class="form-control" maxlength="50" placeholder="저장할 제목 (예: 카페비 줄이기)" aria-label="저장할 제목" />
      <button type="submit" class="btn btn-outline-success text-nowrap" :disabled="saving || !previewed || !title.trim()">
        {{ saving ? '저장 중...' : '저장' }}
      </button>
    </form>
    <p v-if="saveError" class="text-danger small mt-2 mb-0">{{ saveError }}</p>
  </div></div>

  <h6 class="fw-bold">저장한 시뮬레이션</h6>
  <p v-if="savedError" class="text-danger small">{{ savedError }}</p>
  <p v-if="removeError" class="text-danger small">{{ removeError }}</p>
  <ul class="list-group">
    <li v-for="sim in saved.results" :key="sim.id" class="list-group-item">
      <div class="d-flex justify-content-between align-items-center gap-2">
        <button type="button" class="btn btn-link p-0 text-start text-reset text-decoration-none fw-semibold"
                :aria-expanded="openId === sim.id" @click="openId = openId === sim.id ? null : sim.id">
          <i class="bi small me-1" :class="openId === sim.id ? 'bi-chevron-down' : 'bi-chevron-right'"></i>{{ sim.title }}
        </button>
        <span class="d-flex align-items-center gap-2 text-nowrap">
          <span class="fw-semibold" :class="savingClass(sim.period_saving)">{{ savingText(sim.period_saving) }}</span>
          <template v-if="confirmingId === sim.id">
            <button type="button" class="btn btn-sm btn-danger py-0" :disabled="removingId === sim.id" @click="remove(sim)">정말 삭제</button>
            <button type="button" class="btn btn-sm btn-link p-0 text-secondary" @click="confirmingId = null">취소</button>
          </template>
          <button v-else type="button" class="btn btn-sm btn-link text-danger p-0" @click="confirmingId = sim.id">삭제</button>
        </span>
      </div>
      <div class="small text-secondary">{{ sim.start_on }} ~ {{ sim.end_on }} 기준</div>
      <ul v-if="openId === sim.id" class="small mb-0 mt-1 ps-3" data-test="saved-detail">
        <li v-for="i in sim.items" :key="i.id">{{ i.category_name }} {{ won(i.past_amount) }} → {{ won(i.target_amount) }}</li>
      </ul>
    </li>
    <li v-if="!saved.results.length && !savedError" class="list-group-item small text-secondary">저장한 시뮬레이션이 없어요.</li>
  </ul>
  <Pagination :page="savedPage" :has-next="!!saved.next" :has-prev="!!saved.previous" @change="(p) => (savedPage = p)" />
</template>

<style scoped>
.sim-row { display: flex; align-items: center; justify-content: space-between; gap: .75rem; padding: .6rem 0; border-bottom: 1px solid #eef0f3; }
.sim-row:last-child { border-bottom: 0; }
.sim-rate { width: 9.5rem; flex-shrink: 0; }
.saving-stat { white-space: nowrap; font-size: clamp(1.05rem, 2.6vw, 1.75rem); }
details summary { cursor: pointer; }
</style>
