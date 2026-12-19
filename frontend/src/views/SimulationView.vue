<script setup>
import { reactive, ref, watch } from 'vue'
import { fetchSummary } from '@/api/ledger'
import { deleteSimulation, fetchSimulations, previewSimulation, saveSimulation } from '@/api/simulations'
import PeriodPicker from '@/components/PeriodPicker.vue'
import EmptyState from '@/components/EmptyState.vue'
import Pagination from '@/components/Pagination.vue'
import { addDays, dateTime, percent, savingClass, savingText, today, won } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import PageHeader from '@/components/PageHeader.vue'
import { MAX_AMOUNT } from '@/utils/limits'
import { useLoader } from '@/composables/useLoader'

// 지난 기간의 실제 지출을 기준으로, 카테고리별 '목표 금액'(가격 기준)을 정해 아낄 수 있는 금액을 계산합니다.
const period = reactive({ start: addDays(today(), -29), end: today() })
const rows = ref([]) // [{ category, name, past, target, rate }]
const result = ref(null)
const previewed = ref(null) // 지금 보이는 결과를 계산할 때 보낸 요청 (저장할 때 이 값을 그대로 보냄)
const title = ref('')
const error = ref('')
const saveError = ref('')
const calculating = ref(false)
const saving = ref(false)
let version = 0 // 입력이 바뀔 때마다 올림. 바뀌기 전에 보낸 계산의 응답은 버림

// 기간·비율·목표 금액이 바뀌면 보이던 결과는 지금 입력과 맞지 않으므로 지움 (다시 계산해야 저장 가능)
function invalidate() {
  version += 1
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
      category: c.category, name: c.name, past: c.amount, target: c.amount, rate: 0,
    }))
  } else if (baseError.value) {
    rows.value = [] // 다른 기간의 금액이 남아 보이지 않게
  }
}

// 줄일 비율(%)을 바꾸면 목표 금액을 다시 계산
function applyRate(row) {
  row.target = Math.max(0, Math.round(row.past * (1 - row.rate / 100)))
  invalidate()
}

function body() {
  return {
    start: period.start,
    end: period.end,
    items: rows.value
      .filter((r) => r.target !== r.past)
      .map((r) => ({ category: r.category, target_amount: Number(r.target) || 0 })),
  }
}

async function preview() {
  if (calculating.value || baseLoading.value) return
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
    calculating.value = false
  }
}

// 저장한 시뮬레이션 (서버 페이지 단위)
const savedPage = ref(1)
const saved = ref({ results: [], next: null, previous: null, count: 0 })
const removingId = ref(null)
const { error: savedError, run: runSaved } = useLoader('저장한 시뮬레이션을 불러오지 못했어요.')

async function loadSaved() {
  const res = await runSaved(() => fetchSimulations({ page: savedPage.value }))
  if (res) saved.value = res.data
}

async function save() {
  if (!previewed.value || saving.value) return
  if (!title.value.trim()) return alert('제목을 입력해 주세요.')
  saving.value = true
  saveError.value = ''
  try {
    await saveSimulation({ ...previewed.value, title: title.value.trim() })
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
  if (removingId.value || !confirm(`'${sim.title}'을(를) 삭제할까요?`)) return
  removingId.value = sim.id
  try {
    await deleteSimulation(sim.id)
    // 이 쪽의 마지막 항목을 지웠으면 앞 쪽으로
    if (saved.value.results.length === 1 && savedPage.value > 1) savedPage.value -= 1
    else await loadSaved()
  } catch (e) {
    alert(errorMessage(e, '삭제하지 못했어요.'))
  } finally {
    removingId.value = null
  }
}

watch(() => [period.start, period.end], loadBase, { immediate: true })
watch(savedPage, loadSaved, { immediate: true })
</script>

<template>
  <PageHeader title="절약 시뮬레이션" icon="bi-calculator" subtitle="지난 기간의 실제 지출을 기준으로, 카테고리별로 얼마까지 줄이면 얼마를 아낄 수 있는지 계산해요 (횟수가 아니라 금액 기준)">
    <RouterLink to="/challenges/plan" class="btn btn-outline-secondary"><i class="bi bi-sliders me-1"></i>챌린지 시뮬레이션</RouterLink>
  </PageHeader>

  <div class="card mb-4"><div class="card-body">
    <div class="mb-3"><PeriodPicker v-model:start="period.start" v-model:end="period.end" /></div>
    <p v-if="baseError" class="text-danger small mb-0">{{ baseError }}</p>
    <EmptyState v-else-if="!rows.length && !baseLoading" icon="bi-calculator" message="이 기간에 가계부 기록이 없어요.">
      <RouterLink to="/ledger" class="btn btn-sm btn-moi">가계부 쓰러 가기</RouterLink>
    </EmptyState>
    <table v-else-if="rows.length" class="table align-middle">
      <thead><tr><th>카테고리</th><th class="text-end">지난 기간 실제</th><th style="width: 140px">줄일 비율</th><th style="width: 180px">목표 금액</th></tr></thead>
      <tbody>
        <tr v-for="row in rows" :key="row.category">
          <td>{{ row.name }}</td>
          <td class="text-end">{{ won(row.past) }}</td>
          <td>
            <div class="input-group input-group-sm">
              <input v-model.number="row.rate" type="number" min="0" max="100" class="form-control" @input="applyRate(row)" />
              <span class="input-group-text">%</span>
            </div>
          </td>
          <td>
            <div class="input-group input-group-sm">
              <input v-model.number="row.target" type="number" min="0" :max="MAX_AMOUNT" class="form-control" @input="invalidate" />
              <span class="input-group-text">원</span>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
    <button v-if="rows.length && !baseError" type="button" class="btn btn-moi" :disabled="calculating || baseLoading" @click="preview">
      {{ calculating ? '계산 중...' : '계산하기' }}
    </button>
    <p v-if="error" class="text-danger small mt-2 mb-0">{{ error }}</p>
  </div></div>

  <div v-if="result" class="card mb-4 border-success"><div class="card-body">
    <h6 class="fw-bold">결과 ({{ result.start }} ~ {{ result.end }}, {{ result.days }}일 기준)</h6>
    <div class="row text-center my-3">
      <div class="col"><div class="small text-secondary">이 기간에</div><div class="stat-value">{{ savingText(result.period_saving) }}</div></div>
      <div class="col"><div class="small text-secondary">30일 환산</div><div class="stat-value" :class="savingClass(result.monthly_saving)">{{ savingText(result.monthly_saving) }}</div></div>
      <div class="col"><div class="small text-secondary">1년 환산</div><div class="stat-value" :class="savingClass(result.yearly_saving)">{{ savingText(result.yearly_saving) }}</div></div>
    </div>
    <ul class="list-group mb-3">
      <li v-for="item in result.items" :key="item.category ?? 'all'" class="list-group-item d-flex justify-content-between">
        <span>{{ item.category_name }}: {{ won(item.past_amount) }} → {{ won(item.target_amount) }}</span>
        <span :class="savingClass(item.saving)">
          {{ savingText(item.saving) }}<template v-if="item.saving"> ({{ percent(Math.abs(item.saving_rate)) }})</template>
        </span>
      </li>
    </ul>
    <form class="d-flex gap-2" @submit.prevent="save">
      <input v-model="title" class="form-control" maxlength="50" placeholder="저장할 제목 (예: 카페비 줄이기)" />
      <button type="submit" class="btn btn-outline-success text-nowrap" :disabled="saving || !previewed">
        {{ saving ? '저장 중...' : '저장' }}
      </button>
    </form>
    <p v-if="saveError" class="text-danger small mt-2 mb-0">{{ saveError }}</p>
  </div></div>

  <h6 class="fw-bold">저장한 시뮬레이션</h6>
  <p v-if="savedError" class="text-danger small">{{ savedError }}</p>
  <ul class="list-group">
    <li v-for="sim in saved.results" :key="sim.id" class="list-group-item">
      <div class="d-flex justify-content-between">
        <strong>{{ sim.title }}</strong>
        <span>
          <span class="fw-semibold me-2" :class="savingClass(sim.period_saving)">{{ savingText(sim.period_saving) }}</span>
          <button type="button" class="btn btn-sm btn-link text-danger p-0" :disabled="removingId === sim.id" @click="remove(sim)">삭제</button>
        </span>
      </div>
      <div class="small text-secondary">
        {{ sim.start_on }} ~ {{ sim.end_on }} 기준 ·
        <span v-for="i in sim.items" :key="i.id" class="me-2">{{ i.category_name }} {{ won(i.past_amount) }}→{{ won(i.target_amount) }}</span>
        · {{ dateTime(sim.created_at) }}
      </div>
    </li>
    <li v-if="!saved.results.length && !savedError" class="list-group-item small text-secondary">저장한 시뮬레이션이 없어요.</li>
  </ul>
  <Pagination :page="savedPage" :has-next="!!saved.next" :has-prev="!!saved.previous" @change="(p) => (savedPage = p)" />
</template>
