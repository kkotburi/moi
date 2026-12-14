<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { fetchSummary } from '@/api/ledger'
import { deleteSimulation, fetchSimulations, previewSimulation, saveSimulation } from '@/api/simulations'
import PeriodPicker from '@/components/PeriodPicker.vue'
import EmptyState from '@/components/EmptyState.vue'
import { addDays, dateTime, percent, today, won } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import PageHeader from '@/components/PageHeader.vue'
import { MAX_AMOUNT } from '@/utils/limits'

// 지난 기간의 실제 지출을 기준으로, 카테고리별 '목표 금액'(가격 기준)을 정해 아낄 수 있는 금액을 계산합니다.
const period = reactive({ start: addDays(today(), -29), end: today() })
const rows = ref([]) // [{ category, name, past, target, rate }]
const result = ref(null)
const title = ref('')
const saved = ref([])
const error = ref('')

async function loadBase() {
  result.value = null
  error.value = ''
  try {
    const { data } = await fetchSummary({ start: period.start, end: period.end })
    rows.value = data.by_category.map((c) => ({
      category: c.category, name: c.name, past: c.amount, target: c.amount, rate: 0,
    }))
  } catch (e) {
    error.value = errorMessage(e)
  }
}

// 줄일 비율(%)을 바꾸면 목표 금액을 다시 계산
function applyRate(row) {
  row.target = Math.max(0, Math.round(row.past * (1 - row.rate / 100)))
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
  error.value = ''
  try {
    const { data } = await previewSimulation(body())
    result.value = data
  } catch (e) {
    error.value = errorMessage(e)
  }
}

async function save() {
  if (!title.value.trim()) return alert('제목을 입력해 주세요.')
  try {
    await saveSimulation({ ...body(), title: title.value.trim() })
    title.value = ''
    await loadSaved()
  } catch (e) {
    error.value = errorMessage(e)
  }
}

async function loadSaved() {
  const { data } = await fetchSimulations()
  saved.value = data.results
}

async function remove(sim) {
  if (!confirm(`'${sim.title}'을(를) 삭제할까요?`)) return
  await deleteSimulation(sim.id)
  await loadSaved()
}

const totalSaving = (sim) => sim.items.reduce((sum, i) => sum + i.saving, 0)

watch(() => [period.start, period.end], loadBase, { immediate: true })
onMounted(loadSaved)
</script>

<template>
  <PageHeader title="절약 시뮬레이션" icon="bi-calculator" subtitle="지난 기간의 실제 지출을 기준으로, 카테고리별로 얼마까지 줄이면 얼마를 아낄 수 있는지 계산해요 (횟수가 아니라 금액 기준)" />

  <div class="card mb-4"><div class="card-body">
    <div class="mb-3"><PeriodPicker v-model:start="period.start" v-model:end="period.end" /></div>
    <EmptyState v-if="!rows.length" icon="bi-calculator" message="이 기간에 가계부 기록이 없어요.">
      <RouterLink to="/ledger" class="btn btn-sm btn-moi">가계부 쓰러 가기</RouterLink>
    </EmptyState>
    <table v-else class="table align-middle">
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
              <input v-model.number="row.target" type="number" min="0" :max="MAX_AMOUNT" class="form-control" />
              <span class="input-group-text">원</span>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
    <button v-if="rows.length" class="btn btn-moi" @click="preview">계산하기</button>
    <p v-if="error" class="text-danger small mt-2 mb-0">{{ error }}</p>
  </div></div>

  <div v-if="result" class="card mb-4 border-success"><div class="card-body">
    <h6 class="fw-bold">결과 ({{ result.start }} ~ {{ result.end }}, {{ result.days }}일 기준)</h6>
    <div class="row text-center my-3">
      <div class="col"><div class="small text-secondary">이 기간에</div><div class="stat-value">{{ won(result.period_saving) }}</div></div>
      <div class="col"><div class="small text-secondary">30일 환산</div><div class="stat-value text-positive">{{ won(result.monthly_saving) }}</div></div>
      <div class="col"><div class="small text-secondary">1년 환산</div><div class="stat-value text-positive">{{ won(result.yearly_saving) }}</div></div>
    </div>
    <ul class="list-group mb-3">
      <li v-for="item in result.items" :key="item.category ?? 'all'" class="list-group-item d-flex justify-content-between">
        <span>{{ item.category_name }}: {{ won(item.past_amount) }} → {{ won(item.target_amount) }}</span>
        <span :class="item.saving >= 0 ? 'text-positive' : 'text-negative'">{{ won(item.saving) }} ({{ percent(item.saving_rate) }})</span>
      </li>
    </ul>
    <form class="d-flex gap-2" @submit.prevent="save">
      <input v-model="title" class="form-control" maxlength="50" placeholder="저장할 제목 (예: 카페비 줄이기)" />
      <button class="btn btn-outline-success text-nowrap">저장</button>
    </form>
  </div></div>

  <h6 class="fw-bold">저장한 시뮬레이션</h6>
  <ul class="list-group">
    <li v-for="sim in saved" :key="sim.id" class="list-group-item">
      <div class="d-flex justify-content-between">
        <strong>{{ sim.title }}</strong>
        <span>
          <span class="text-positive fw-semibold me-2">{{ won(totalSaving(sim)) }} 절약</span>
          <button class="btn btn-sm btn-link text-danger p-0" @click="remove(sim)">삭제</button>
        </span>
      </div>
      <div class="small text-secondary">
        {{ sim.start_on }} ~ {{ sim.end_on }} 기준 ·
        <span v-for="i in sim.items" :key="i.id" class="me-2">{{ i.category_name }} {{ won(i.past_amount) }}→{{ won(i.target_amount) }}</span>
        · {{ dateTime(sim.created_at) }}
      </div>
    </li>
    <li v-if="!saved.length" class="list-group-item small text-secondary">저장한 시뮬레이션이 없어요.</li>
  </ul>
</template>
