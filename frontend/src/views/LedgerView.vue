<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { deleteExpense, fetchCategories, fetchExpenses, fetchSummary } from '@/api/ledger'
import PeriodPicker from '@/components/PeriodPicker.vue'
import CategoryBars from '@/components/CategoryBars.vue'
import EmptyState from '@/components/EmptyState.vue'
import { addDays, count, firstDayOfMonth, percent, today, won } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import ExpenseForm from '@/components/ExpenseForm.vue'
import PageHeader from '@/components/PageHeader.vue'
import { useLoader } from '@/composables/useLoader'
import { useAuthStore } from '@/stores/auth'
import { fixedCodesOf } from '@/utils/categories'
import { askConfirm, showAlert } from '@/utils/dialog'

const auth = useAuthStore()

const categories = ref([])
const categoriesLoaded = ref(false)
const categoriesError = ref('')
const period = reactive({ start: firstDayOfMonth(), end: today(), category: '' })
const list = ref({ count: 0, results: [], next: null, previous: null })
const summary = ref(null)
const editingId = ref(null) // 목록에서 그 자리에 수정 칸을 연 기록
const removingId = ref(null)
const justAdded = ref('') // 새 기록을 추가한 직후 안내: '' | 'spent'(분석 보기) | 'upcoming'(예정 지출)
// 미래 지출: 저장은 하되 그 날짜가 되기 전에는 합계에 넣지 않음 (합계는 서버가 오늘까지만 더함)
const isUpcoming = (date) => date > today()
const MAX_PERIOD_DAYS = 366 // 서버가 받는 가장 긴 기간
// 기간·카테고리를 빠르게 바꿔도 마지막 조건의 응답만 반영
const { loading, error, run } = useLoader('가계부를 불러오지 못했어요.')
// 무한 스크롤: 목록 끝이 가까워지면 다음 20건을 이어 붙임
const PAGE_SIZE = 20 // 서버의 한 쪽 개수 (backend/config/settings.py)
const { loading: loadingMore, error: moreError, run: runMore } = useLoader('기록을 더 불러오지 못했어요.')
const moreEl = ref(null)
let pages = 1 // 지금까지 불러온 쪽수
let version = 0 // 목록을 처음부터 다시 불러오면 바뀜. 그 전에 요청한 다음 쪽은 버림
let observer = null

// 고정비 (12/20 결정): 내가 고정비로 보는 카테고리를 고름. 고른 카테고리는 줄이기 추천·시뮬레이션·규칙 챌린지에서 빠짐
const fixedCodes = computed(() => fixedCodesOf(auth.user))
const codeOf = (categoryId) => categories.value.find((c) => c.id === categoryId)?.code
const isFixed = (categoryId) => fixedCodes.value.includes(codeOf(categoryId))
const fixedTotal = computed(() => (summary.value?.by_category || [])
  .filter((c) => fixedCodes.value.includes(c.code)).reduce((sum, c) => sum + c.amount, 0))
const fixedNames = computed(() => categories.value.filter((c) => fixedCodes.value.includes(c.code)).map((c) => c.name))
// 카테고리로 거르면 그 카테고리의 기간 합계도 보여 줌
const picked = computed(() => {
  const category = categories.value.find((c) => c.id === period.category)
  if (!category) return null
  return summary.value?.by_category.find((c) => c.category === category.id) || { name: category.name, amount: 0, count: 0, ratio: 0 }
})
const editingFixed = ref(false)
const fixedDraft = ref([])
const savingFixed = ref(false)

function startFixedEdit() {
  fixedDraft.value = [...fixedCodes.value]
  editingFixed.value = true
}

function toggleFixed(code) {
  const i = fixedDraft.value.indexOf(code)
  if (i >= 0) fixedDraft.value.splice(i, 1)
  else fixedDraft.value.push(code)
}

async function saveFixed(codes) {
  if (savingFixed.value) return
  savingFixed.value = true
  try {
    await auth.updateProfile({ fixed_cost_codes: codes }) // null = 기본값(주거·공과금·통신·보험·구독·교육)으로
    editingFixed.value = false
  } catch (e) {
    showAlert(errorMessage(e, '고정비를 저장하지 못했어요.'))
  } finally {
    savingFixed.value = false
  }
}

// 보던 쪽까지 한 번에 다시 불러와서, 고치거나 지운 뒤에도 보던 자리가 그대로 남음
async function load() {
  version += 1
  const params = { start: period.start, end: period.end }
  if (pages > 1) params.page_size = pages * PAGE_SIZE
  if (period.category) params.category = period.category
  const res = await run(() => Promise.all([fetchExpenses(params), fetchSummary({ start: period.start, end: period.end })]))
  if (!res) return
  const [l, s] = res
  list.value = l.data
  summary.value = s.data
  if (l.data.next) pages = l.data.results.length / PAGE_SIZE // 서버가 정한 최대 개수보다 많이 보던 경우
  watchEnd()
}

async function loadMore() {
  if (!list.value.next || loading.value || loadingMore.value || error.value) return
  const mine = version
  const params = { start: period.start, end: period.end, page: pages + 1 }
  if (period.category) params.category = period.category
  const res = await runMore(() => fetchExpenses(params))
  if (res && mine === version) {
    pages += 1
    const seen = new Set(list.value.results.map((e) => e.id)) // 다른 탭에서 추가해 한 칸씩 밀린 기록이 두 번 나오지 않게
    list.value = { ...res.data, results: [...list.value.results, ...res.data.results.filter((e) => !seen.has(e.id))] }
  }
  if (!moreError.value) watchEnd() // 실패하면 저절로 되풀이하지 않고 버튼으로 다시 시도
}

// 다시 관찰하면 지금 보이는지부터 알려 주므로, 한 번 불러와도 목록이 짧으면 이어서 불러옴
async function watchEnd() {
  await nextTick()
  observer?.disconnect()
  if (observer && moreEl.value) observer.observe(moreEl.value)
}

if (typeof IntersectionObserver !== 'undefined') {
  observer = new IntersectionObserver((entries) => { if (entries.some((e) => e.isIntersecting)) loadMore() }, { rootMargin: '400px' })
}
onBeforeUnmount(() => { observer?.disconnect(); observer = null })

async function onAdded(body) {
  justAdded.value = isUpcoming(body.spent_on) ? 'upcoming' : 'spent'
  await load()
}

async function onEdited() {
  editingId.value = null
  await load()
}

// 내일부터 마지막 예정 지출까지로 기간을 바꿔 목록에서 보여 줌
function showUpcoming() {
  const tomorrow = addDays(today(), 1)
  const last = summary.value?.upcoming?.last_date || tomorrow
  const limit = addDays(tomorrow, MAX_PERIOD_DAYS - 1)
  Object.assign(period, { start: tomorrow, end: last < limit ? last : limit, category: '' })
}

async function remove(expense) {
  if (removingId.value || !(await askConfirm(`'${expense.title}' 기록을 삭제할까요?`, { okText: '삭제', danger: true }))) return
  removingId.value = expense.id
  try {
    await deleteExpense(expense.id)
    await load()
  } catch (e) {
    showAlert(errorMessage(e, '삭제하지 못했어요.'))
  } finally {
    removingId.value = null
  }
}

onMounted(async () => {
  try {
    categories.value = (await fetchCategories()).data
    categoriesLoaded.value = true
  } catch (e) {
    categoriesError.value = errorMessage(e, '카테고리를 불러오지 못했어요.')
  }
})
// 같은 날짜의 기록을 묶고 날짜마다 합계. 마지막 날짜는 아직 덜 불러왔을 수 있어 다 불러온 뒤에 합계를 보여 줌
const days = computed(() => {
  const groups = []
  for (const e of list.value.results) {
    let g = groups[groups.length - 1]
    if (!g || g.date !== e.spent_on) groups.push((g = { date: e.spent_on, total: 0, items: [] }))
    g.items.push(e)
    g.total += Number(e.amount) || 0
  }
  if (list.value.next && groups.length) groups[groups.length - 1].partial = true
  return groups
})

watch(() => ({ ...period }), () => { editingId.value = null; pages = 1; return load() }, { immediate: true, deep: true })
</script>

<template>
  <PageHeader title="가계부" subtitle="기간을 정해 지출을 기록하고, 계획한 소비와 충동 소비를 나눠 봐요" />

  <div v-if="categoriesError" class="alert alert-warning small">{{ categoriesError }}</div>
  <div v-else-if="categoriesLoaded && !categories.length" class="alert alert-warning small">
    카테고리 데이터가 아직 없어요. 잠시 후 다시 시도해 주세요.
  </div>

  <div class="row g-4">
    <div class="col-lg-4">
      <div class="card mb-4 form-card"><div class="card-body">
        <h6 class="fw-bold mb-3">기록 추가</h6>
        <ExpenseForm :categories="categories" @saved="onAdded" />
        <p v-if="justAdded === 'upcoming'" class="small mb-0 mt-3 text-success" data-test="added-upcoming">
          <i class="bi bi-check-circle me-1"></i>예정 지출로 저장했어요.
          <button type="button" class="btn btn-sm btn-link p-0 align-baseline fw-semibold" @click="showUpcoming">예정 지출 보기 →</button>
        </p>
        <p v-else-if="justAdded" class="small mb-0 mt-3 text-success" data-test="added">
          <i class="bi bi-check-circle me-1"></i>기록했어요. <RouterLink to="/analysis" class="fw-semibold">이번 달 분석 보기 →</RouterLink>
        </p>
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
            <div class="text-secondary small">{{ isUpcoming(period.end) ? '오늘까지 총지출' : '기간 총지출' }} ({{ isUpcoming(period.start) ? 0 : summary.days }}일)</div>
            <div class="stat-value">{{ won(summary.total) }}</div>
            <div class="small text-secondary">계획 {{ won(summary.planned_amount) }} · 충동 {{ won(summary.impulse_amount) }}</div>
            <div class="small text-secondary" data-test="fixed-total">고정비 {{ won(fixedTotal) }} · 그 외 {{ won(summary.total - fixedTotal) }}</div>
          </div>
          <div class="col-md-7"><CategoryBars :rows="summary.by_category" /></div>
        </div>
        <p v-if="summary?.upcoming?.count" class="picked small mb-2 d-flex flex-wrap gap-2 align-items-center" data-test="upcoming">
          <span><i class="bi bi-calendar-plus me-1"></i><strong>예정 지출</strong> {{ summary.upcoming.count }}건 · {{ won(summary.upcoming.amount) }}</span>
          <span class="text-secondary">그 날짜가 되면 합계에 들어가요.</span>
          <button type="button" class="btn btn-sm btn-link p-0 ms-auto" data-test="show-upcoming" @click="showUpcoming">보기</button>
        </p>
        <p v-if="summary && picked" class="picked small mb-2" data-test="picked-total">
          <strong>{{ picked.name }}</strong> {{ won(picked.amount) }} · {{ picked.count }}건 · 전체 지출의 {{ percent(picked.ratio) }}
        </p>
        <div class="fixed-box mt-2" data-test="fixed-box">
          <div v-if="!editingFixed" class="d-flex flex-wrap align-items-center gap-2 small">
            <span class="fw-semibold"><i class="bi bi-lock me-1"></i>고정비</span>
            <span class="text-secondary">{{ fixedNames.length ? fixedNames.join(' · ') : '없음' }}</span>
            <button type="button" class="btn btn-sm btn-link p-0 ms-auto" data-test="fixed-edit" @click="startFixedEdit">고정비 정하기</button>
          </div>
          <template v-else>
            <div class="small fw-semibold mb-1">고정비로 볼 카테고리를 골라 주세요</div>
            <p class="small text-secondary mb-2">매달 정해진 돈이 나가는 카테고리예요. 고른 카테고리는 줄이기 추천·시뮬레이션·규칙 챌린지에서 빠져요.</p>
            <div class="chips mb-2">
              <button v-for="c in categories" :key="c.id" type="button" class="chip" :class="{ active: fixedDraft.includes(c.code) }"
                      :data-test="`fixed-${c.code}`" @click="toggleFixed(c.code)">{{ c.name }}</button>
            </div>
            <div class="d-flex gap-2">
              <button type="button" class="btn btn-sm btn-moi" :disabled="savingFixed" data-test="fixed-save" @click="saveFixed([...fixedDraft])">저장</button>
              <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="savingFixed" @click="editingFixed = false">취소</button>
              <button type="button" class="btn btn-sm btn-link ms-auto" :disabled="savingFixed" data-test="fixed-reset" @click="saveFixed(null)">기본값으로</button>
            </div>
          </template>
        </div>
      </div></div>

      <div v-if="list.results.length" class="list-group">
        <template v-for="d in days" :key="d.date">
          <div class="list-group-item day-head d-flex justify-content-between small" data-test="day-head">
            <span class="fw-semibold">{{ d.date }}<span v-if="isUpcoming(d.date)" class="badge text-bg-info ms-2" data-test="upcoming-badge">예정</span></span><span v-if="!d.partial" class="text-secondary">{{ won(d.total) }}</span>
          </div>
        <template v-for="e in d.items" :key="e.id">
        <div v-if="editingId === e.id" class="list-group-item py-3" data-test="edit-row">
          <ExpenseForm :categories="categories" :expense="e" @saved="onEdited" @cancel="editingId = null" />
        </div>
        <div v-else class="list-group-item d-flex align-items-center gap-3">
          <span class="badge text-bg-light">{{ e.category_name }}</span>
          <div class="flex-grow-1">
            <div>{{ e.title }} <span v-if="!e.is_planned" class="badge impulse">충동</span>
              <span v-if="isFixed(e.category)" class="badge text-bg-light" data-test="fixed-badge">고정비</span></div>
            <div v-if="e.memo" class="small text-secondary">{{ e.memo }}</div>
          </div>
          <span class="fw-semibold">{{ won(e.amount) }}</span>
          <button type="button" class="btn btn-sm btn-link" @click="editingId = e.id">수정</button>
          <button type="button" class="btn btn-sm btn-link text-danger" :disabled="removingId === e.id" @click="remove(e)">삭제</button>
        </div>
        </template>
        </template>
      </div>
      <EmptyState v-else icon="bi-journal-text" message="이 기간에 기록이 없어요." />
      <div v-if="list.next" ref="moreEl" class="text-center mt-3" data-test="more">
        <p v-if="moreError" class="text-danger small mb-2">{{ moreError }}</p>
        <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="loadingMore" @click="loadMore">
          {{ loadingMore ? '불러오는 중…' : moreError ? '다시 시도' : '더 보기' }}
        </button>
      </div>
      <p v-if="list.results.length" class="text-center small text-secondary mt-2 mb-0" data-test="shown">
        {{ list.next ? `전체 ${count(list.count)}건 중 ${count(list.results.length)}건` : `전체 ${count(list.results.length)}건` }}
      </p>
    </div>
  </div>
</template>

<style scoped>
/* 넓은 화면에서는 목록을 내려도 기록 칸이 보이게 */
@media (min-width: 992px) {
  .form-card { position: sticky; top: 84px; }
}
.day-head { background: var(--moi-well); padding-top: 0.5rem; padding-bottom: 0.5rem; }
/* 충동 소비는 '충동 소비' 버튼처럼 노란색 (로고의 노랑) */
.impulse { background: var(--moi-like); color: var(--moi-text); }
.picked { background: var(--moi-well); border-radius: var(--moi-radius); padding: .5rem .75rem; }
.fixed-box { border-top: 1px dashed var(--moi-border); padding-top: 0.5rem; }
</style>
