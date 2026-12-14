<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { createExpense, deleteExpense, fetchCategories, fetchExpenses, fetchSummary, updateExpense } from '@/api/ledger'
import PeriodPicker from '@/components/PeriodPicker.vue'
import CategoryBars from '@/components/CategoryBars.vue'
import Pagination from '@/components/Pagination.vue'
import EmptyState from '@/components/EmptyState.vue'
import { firstDayOfMonth, today, won } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import PageHeader from '@/components/PageHeader.vue'
import { MAX_AMOUNT } from '@/utils/limits'

const categories = ref([])
const period = reactive({ start: firstDayOfMonth(), end: today(), category: '', page: 1 })
const list = ref({ results: [], next: null, previous: null })
const summary = ref(null)
const error = ref('')

const emptyForm = () => ({ id: null, category: '', title: '', amount: '', spent_on: today(), is_planned: true, memo: '' })
const form = reactive(emptyForm())

async function load() {
  error.value = ''
  try {
    const params = { start: period.start, end: period.end, page: period.page }
    if (period.category) params.category = period.category
    const [l, s] = await Promise.all([fetchExpenses(params), fetchSummary({ start: period.start, end: period.end })])
    list.value = l.data
    summary.value = s.data
  } catch (e) {
    error.value = errorMessage(e)
  }
}

async function submit() {
  const { id, ...body } = form
  try {
    if (id) await updateExpense(id, body)
    else await createExpense(body)
    Object.assign(form, emptyForm(), { category: body.category })
    await load()
  } catch (e) {
    alert(errorMessage(e))
  }
}

function edit(expense) {
  Object.assign(form, {
    id: expense.id, category: expense.category, title: expense.title, amount: expense.amount,
    spent_on: expense.spent_on, is_planned: expense.is_planned, memo: expense.memo,
  })
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

async function remove(expense) {
  if (!confirm(`'${expense.title}' 기록을 삭제할까요?`)) return
  await deleteExpense(expense.id)
  await load()
}

onMounted(async () => {
  const { data } = await fetchCategories()
  categories.value = data
})
watch(() => [period.start, period.end, period.category], () => { period.page = 1 })
watch(() => ({ ...period }), load, { immediate: true, deep: true })
</script>

<template>
  <PageHeader title="가계부" icon="bi-journal-text" subtitle="기간을 정해 지출을 기록하고, 계획한 소비와 충동 소비를 나눠 봐요" />

  <div v-if="!categories.length" class="alert alert-warning small">
    카테고리 데이터가 아직 없어요. 관리자 화면(/admin)에서 카테고리를 먼저 추가해 주세요.
  </div>

  <div class="row g-4">
    <div class="col-lg-4">
      <div class="card mb-4"><div class="card-body">
        <h6 class="fw-bold mb-3">{{ form.id ? '기록 수정' : '기록 추가' }}</h6>
        <form @submit.prevent="submit">
          <select v-model="form.category" class="form-select mb-2" required>
            <option value="" disabled>카테고리</option>
            <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
          </select>
          <input v-model="form.title" class="form-control mb-2" maxlength="50" placeholder="내용 (예: 점심)" required />
          <input v-model.number="form.amount" type="number" min="1" :max="MAX_AMOUNT" class="form-control mb-2" placeholder="금액 (원)" required />
          <input v-model="form.spent_on" type="date" :max="today()" class="form-control mb-2" required />
          <div class="form-check mb-2">
            <input id="planned" v-model="form.is_planned" type="checkbox" class="form-check-input" />
            <label for="planned" class="form-check-label small">계획한 소비 (체크 해제 = 충동 소비)</label>
          </div>
          <input v-model="form.memo" class="form-control mb-3" maxlength="200" placeholder="메모 (선택)" />
          <div class="d-flex gap-2">
            <button class="btn btn-moi flex-grow-1">{{ form.id ? '수정' : '추가' }}</button>
            <button v-if="form.id" type="button" class="btn btn-outline-secondary" @click="Object.assign(form, emptyForm())">취소</button>
          </div>
        </form>
      </div></div>
    </div>

    <div class="col-lg-8">
      <div class="card mb-3"><div class="card-body">
        <div class="d-flex flex-wrap justify-content-between gap-2 mb-3">
          <PeriodPicker v-model:start="period.start" v-model:end="period.end" />
          <select v-model="period.category" class="form-select form-select-sm w-auto">
            <option value="">전체 카테고리</option>
            <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
          </select>
        </div>
        <p v-if="error" class="text-danger small">{{ error }}</p>
        <div v-if="summary" class="row">
          <div class="col-md-5 mb-3">
            <div class="text-secondary small">기간 총지출 ({{ summary.days }}일)</div>
            <div class="stat-value">{{ won(summary.total) }}</div>
            <div class="small text-secondary">계획 {{ won(summary.planned_amount) }} · 충동 {{ won(summary.impulse_amount) }}</div>
          </div>
          <div class="col-md-7"><CategoryBars :rows="summary.by_category" /></div>
        </div>
      </div></div>

      <div v-if="list.results.length" class="list-group">
        <div v-for="e in list.results" :key="e.id" class="list-group-item d-flex align-items-center gap-3">
          <span class="badge" :style="{ background: e.category_color }">{{ e.category_name }}</span>
          <div class="flex-grow-1">
            <div>{{ e.title }} <span v-if="!e.is_planned" class="badge text-bg-warning">충동</span></div>
            <div class="small text-secondary">{{ e.spent_on }}<template v-if="e.memo"> · {{ e.memo }}</template></div>
          </div>
          <span class="fw-semibold">{{ won(e.amount) }}</span>
          <button class="btn btn-sm btn-link" @click="edit(e)">수정</button>
          <button class="btn btn-sm btn-link text-danger" @click="remove(e)">삭제</button>
        </div>
      </div>
      <EmptyState v-else icon="bi-journal-text" message="이 기간에 기록이 없어요." />
      <Pagination :page="period.page" :has-next="!!list.next" :has-prev="!!list.previous" @change="(p) => (period.page = p)" />
    </div>
  </div>
</template>
