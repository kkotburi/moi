<script setup>
// 성공 캘린더: 본인 일일 기록 추가·수정·삭제와 달성 현황. 날짜 규칙과 성공 판정은 서버 응답을 그대로 씁니다.
import { computed, ref } from 'vue'
import { deleteChallengeLog, fetchChallengeLogs, fetchLedgerSuggestion, saveChallengeLog } from '@/api/challenges'
import { percent, today, won } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import FormAlert from '@/components/FormAlert.vue'
import { useLoader } from '@/composables/useLoader'

const props = defineProps({
  challengeId: { type: [String, Number], required: true },
  startOn: { type: String, required: true },
  endOn: { type: String, required: true },
})
const WEEK = ['일', '월', '화', '수', '목', '금', '토']

const data = ref(null) // { rule, records, summary }
const { loading, error, run } = useLoader('기록을 불러오지 못했어요.')
const editing = ref(null) // 고른 날짜 'YYYY-MM-DD'
const value = ref('')
const saving = ref(false)
const saveError = ref('')
const suggestion = ref(null) // 가계부에서 불러온 값과 근거
const importing = ref(false)

const todayIso = today()
const monthOf = (iso) => iso.slice(0, 7)
// 처음 보이는 달: 오늘이 기간 안이면 이번 달, 아니면 가까운 끝의 달
const month = ref(monthOf(todayIso < props.startOn ? props.startOn : todayIso > props.endOn ? props.endOn : todayIso))

const byDate = computed(() => Object.fromEntries((data.value?.records || []).map((r) => [r.date, r])))
const isMoney = computed(() => data.value?.rule.type !== 'max_count')
const show = (v) => (isMoney.value ? won(v) : `${v}회`)
// 일주일·기간 전체 목표는 그날까지 더한 값으로 판정하므로 지금까지 얼마나 썼는지 함께 보여 줌
const usage = computed(() => data.value?.summary.usage || null)
const spanName = computed(() => (usage.value?.span !== 'week' ? '기간 전체' : todayIso > props.endOn ? '마지막 주' : '이번 주'))
const canPrev = computed(() => month.value > monthOf(props.startOn))
const canNext = computed(() => month.value < monthOf(props.endOn))

// 기록할 수 있는 날: 서버가 알려 준 first_day ~ last_day
function recordable(iso) {
  const s = data.value?.summary
  return !!s?.last_day && iso >= s.first_day && iso <= s.last_day
}

const cells = computed(() => {
  const [y, m] = month.value.split('-').map(Number)
  const blanks = new Date(y, m - 1, 1).getDay()
  const last = new Date(y, m, 0).getDate()
  const pad = (n) => String(n).padStart(2, '0')
  const days = Array.from({ length: last }, (_, i) => {
    const iso = `${y}-${pad(m)}-${pad(i + 1)}`
    const record = byDate.value[iso]
    return {
      iso, day: i + 1, record,
      inPeriod: iso >= props.startOn && iso <= props.endOn,
      enabled: recordable(iso),
      state: record ? (record.success ? 'ok' : 'no') : '',
    }
  })
  return [...Array(blanks).fill(null), ...days]
})

function shift(step) {
  const [y, m] = month.value.split('-').map(Number)
  const d = new Date(y, m - 1 + step, 1)
  month.value = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`
}

async function load() {
  const res = await run(() => fetchChallengeLogs(props.challengeId))
  if (res) data.value = res.data
}

function open(iso) {
  if (!recordable(iso)) return
  editing.value = iso
  value.value = byDate.value[iso]?.value ?? ''
  saveError.value = ''
  suggestion.value = null
}

async function importLedger() {
  if (importing.value) return
  importing.value = true
  saveError.value = ''
  const day = editing.value
  try {
    const { data } = await fetchLedgerSuggestion(props.challengeId, day)
    if (editing.value !== day) return // 그사이 다른 날짜를 고름
    suggestion.value = data
    value.value = data.value
  } catch (e) {
    saveError.value = errorMessage(e, '가계부를 불러오지 못했어요.')
  } finally {
    importing.value = false
  }
}

async function save() {
  if (saving.value) return
  const v = Number(value.value)
  if (value.value === '' || !Number.isInteger(v) || v < 0) {
    saveError.value = '0 이상의 정수로 입력해 주세요. 사지 않았다면 0이에요.'
    return
  }
  saving.value = true
  saveError.value = ''
  try {
    await saveChallengeLog(props.challengeId, editing.value, v)
    editing.value = null
    await load()
  } catch (e) {
    saveError.value = errorMessage(e, '저장하지 못했어요.')
  } finally {
    saving.value = false
  }
}

async function remove() {
  if (saving.value || !confirm(`${editing.value} 기록을 지울까요? 미기록으로 돌아가요.`)) return
  saving.value = true
  try {
    await deleteChallengeLog(props.challengeId, editing.value)
    editing.value = null
    await load()
  } catch (e) {
    saveError.value = errorMessage(e, '지우지 못했어요.')
  } finally {
    saving.value = false
  }
}

load()
</script>

<template>
  <p v-if="error" class="text-danger small">{{ error }} <button type="button" class="btn btn-link btn-sm p-0" @click="load">다시 시도</button></p>
  <p v-else-if="loading && !data" class="small text-secondary">불러오는 중...</p>
  <div v-if="data" class="row g-3">
    <div class="col-md-7">
      <div class="card"><div class="card-body">
        <div class="d-flex justify-content-between align-items-center mb-3">
          <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="!canPrev" aria-label="이전 달" @click="shift(-1)"><i class="bi bi-chevron-left"></i></button>
          <strong data-test="month">{{ month.replace('-', '년 ') }}월</strong>
          <button type="button" class="btn btn-sm btn-outline-secondary" :disabled="!canNext" aria-label="다음 달" @click="shift(1)"><i class="bi bi-chevron-right"></i></button>
        </div>
        <div class="days">
          <b v-for="w in WEEK" :key="w" class="small text-secondary">{{ w }}</b>
          <template v-for="(c, i) in cells" :key="c ? c.iso : `blank-${i}`">
            <span v-if="!c"></span>
            <button v-else type="button" class="day" :class="[c.state, { today: c.iso === todayIso, out: !c.inPeriod, picked: editing === c.iso }]"
                    :disabled="!c.enabled" :data-date="c.iso" @click="open(c.iso)">
              {{ c.day }}<small v-if="c.record">{{ c.record.success ? '✓' : '×' }}</small>
            </button>
          </template>
        </div>
        <p class="small mt-3 mb-1"><span class="text-positive fw-semibold">✓ 성공</span> · <span class="text-negative fw-semibold">× 미달성</span> · 빈칸 미기록 · 테두리 오늘</p>
        <p class="small text-secondary mb-0">기록할 수 있는 날: {{ data.summary.first_day }} ~ {{ data.summary.last_day || '아직 없음' }} (날짜를 눌러 기록)</p>

        <form v-if="editing" class="editor mt-3" novalidate @submit.prevent="save">
          <label class="form-label" for="log-value">{{ editing }} · {{ data.rule.value_label }}</label>
          <div class="input-group mb-2">
            <input id="log-value" v-model="value" type="number" min="0" :max="data.rule.value_max" step="1" class="form-control" placeholder="사지 않았다면 0" required />
            <span class="input-group-text">{{ isMoney ? '원' : '회' }}</span>
          </div>
          <button type="button" class="btn btn-sm btn-outline-secondary mb-2" :disabled="importing" data-test="import-ledger" @click="importLedger">
            <i class="bi bi-journal-arrow-down me-1"></i>{{ importing ? '불러오는 중' : '가계부에서 불러오기' }}
          </button>
          <div v-if="suggestion" class="small mb-2" data-test="suggestion">
            {{ suggestion.basis }} → {{ show(suggestion.value) }} ({{ suggestion.success ? '성공' : '미달성' }} 예상). 확인 후 저장하세요.
            <ul v-if="suggestion.expenses.length" class="mb-0 ps-3 text-secondary">
              <li v-for="(e, i) in suggestion.expenses" :key="i">{{ e.title }} {{ won(e.amount) }}</li>
            </ul>
          </div>
          <p class="small text-secondary mb-2">목표 {{ data.rule.text }} — {{ usage ? `${usage.span === 'week' ? '그 주' : '시작'}부터 그날까지 더한 값이 목표 이하이면 성공이에요.` : '목표값 이하이면 성공이에요.' }}</p>
          <FormAlert class="mb-2" :message="saveError" />
          <div class="d-flex gap-2">
            <button class="btn btn-sm btn-moi" :disabled="saving">저장</button>
            <button v-if="byDate[editing]" type="button" class="btn btn-sm btn-outline-danger" :disabled="saving" @click="remove">기록 지우기</button>
            <button type="button" class="btn btn-sm btn-outline-secondary ms-auto" @click="editing = null">취소</button>
          </div>
        </form>
      </div></div>
    </div>

    <div class="col-md-5">
      <div class="card"><div class="card-body">
        <h6 class="fw-bold">나의 달성 현황</h6>
        <div class="d-flex justify-content-between align-items-end">
          <span class="stat-value text-moi" data-test="success">{{ data.summary.success_days }} / {{ data.summary.total_days }}일</span>
          <span class="fw-semibold">{{ percent(data.summary.progress) }}</span>
        </div>
        <div class="progress my-2" style="height: 8px"><div class="progress-bar" :style="{ width: `${data.summary.progress * 100}%` }"></div></div>
        <p class="small mb-2" data-test="counts">성공 {{ data.summary.success_days }}일 · 미달성 {{ data.summary.failed_days }}일 · 미기록 {{ data.summary.missing_days }}일</p>
        <p class="small text-secondary mb-3">전체 {{ data.summary.challenge_days }}일 중 기록 가능 {{ data.summary.total_days }}일 (참여한 날부터)</p>
        <div v-if="usage" class="usage small mb-3" data-test="usage">
          <div class="d-flex justify-content-between">
            <span>{{ spanName }} 목표</span><strong :class="usage.used > usage.limit ? 'text-negative' : ''">{{ show(usage.used) }} / {{ show(usage.limit) }}</strong>
          </div>
          <div class="text-secondary">{{ usage.used > usage.limit ? `${show(usage.used - usage.limit)} 넘었어요` : `${show(usage.limit - usage.used)} 남았어요` }}</div>
        </div>
        <button v-if="recordable(todayIso)" type="button" class="btn btn-moi w-100" @click="open(todayIso)">
          오늘 기록{{ byDate[todayIso] ? ' 수정' : '하기' }} <i class="bi bi-plus-lg"></i>
        </button>
        <p v-if="byDate[todayIso]" class="small text-secondary mt-2 mb-0">오늘: {{ show(byDate[todayIso].value) }} ({{ byDate[todayIso].success ? '성공' : '미달성' }})</p>
        <p class="small text-secondary mt-3 mb-0">매일 기록할 값: {{ data.rule.value_label }}. {{ usage
          ? `사지 않은 날은 0으로 입력해 주세요. 목표를 넘은 날부터 ${usage.span === 'week' ? '그 주' : '기간'}이 끝날 때까지는 미달성이에요.${usage.span === 'week' ? ' 일주일은 시작일부터 7일씩 세요.' : ''}`
          : '사지 않은 날은 0으로 입력하면 성공이에요.' }}</p>
      </div></div>
    </div>
  </div>
</template>

<style scoped>
.days { display: grid; grid-template-columns: repeat(7, 1fr); gap: 5px; text-align: center; align-items: center; }
.day { height: 44px; border: 0; border-radius: 10px; background: #eef3ff; font-size: 0.85rem; font-weight: 600; display: flex; flex-direction: column; align-items: center; justify-content: center; line-height: 1.1; }
.day small { font-size: 0.7rem; }
.day:disabled { background: none; color: #a5afb5; cursor: default; }
.day.out { opacity: 0.45; }
.day.ok { background: var(--moi-positive-soft); color: var(--moi-positive); }
.day.no { background: var(--moi-negative-soft); color: var(--moi-negative); }
.day.today { outline: 2px solid var(--moi-primary); }
.day.picked { box-shadow: 0 0 0 3px #c9d8ff; }
.usage { background: #f5f7fb; border-radius: 10px; padding: 0.55rem 0.75rem; }
.editor { background: #f5f7fb; border-radius: 12px; padding: 0.85rem; }
</style>
