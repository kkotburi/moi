<script setup>
// AI 챌린지 추천: 서버가 패턴·후보·금액을 계산하고, AI 는 후보 중에서 골라 이유와 팁을 씁니다.
// Agent 는 추천만 합니다. 챌린지 만들기·참여는 사용자가 버튼으로 직접 합니다.
import { reactive, ref } from 'vue'
import { recommendChallenges } from '@/api/coach'
import { fetchChallenge } from '@/api/challenges'
import { useAuthStore } from '@/stores/auth'
import PageHeader from '@/components/PageHeader.vue'
import PeriodPicker from '@/components/PeriodPicker.vue'
import ChallengeCard from '@/components/ChallengeCard.vue'
import ChallengeCreatePanel from '@/components/ChallengeCreatePanel.vue'
import { addDays, daysBetween, percent, today, won } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import { IS_DEV } from '@/utils/dev'

const STATUS = {
  ok: { label: 'AI 추천', cls: 'text-bg-primary' },
  fallback: { label: '규칙 기반 추천', cls: 'text-bg-warning' },
  insufficient: { label: '기록 부족', cls: 'text-bg-secondary' },
}

const period = reactive({ start: addDays(today(), -29), end: today() })
const data = ref(null)
const loading = ref(false)
const error = ref('')
const creating = ref(null) // 만들기 패널을 연 추천의 candidate_id
const popularCards = ref([]) // 기록 부족일 때 보여 줄 인기 모임 (카드에 쓸 전체 정보)

// 추천은 AI 크레딧을 쓰므로, 다른 화면에 갔다가 뒤로 와도 마지막 결과를 다시 보여 줍니다. (탭을 닫으면 지워짐)
const auth = useAuthStore()
const storeKey = `moi-recommend:${auth.user?.username || 'me'}`
function restore() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(storeKey) || 'null')
    if (!saved?.data) return
    Object.assign(period, saved.period)
    data.value = saved.data
  } catch {
    sessionStorage.removeItem(storeKey)
  }
}

async function loadPopular() {
  popularCards.value = []
  const list = data.value?.status === 'insufficient' ? data.value.popular || [] : []
  const cards = await Promise.all(list.map((p) => fetchChallenge(p.id).then((r) => r.data).catch(() => null)))
  popularCards.value = cards.filter(Boolean)
}

async function run() {
  if (loading.value) return
  loading.value = true
  error.value = ''
  creating.value = null
  try {
    data.value = (await recommendChallenges(period.start, period.end)).data
    sessionStorage.setItem(storeKey, JSON.stringify({ period: { ...period }, data: data.value }))
    loadPopular()
  } catch (e) {
    error.value = errorMessage(e, '추천을 받지 못했어요.')
  } finally {
    loading.value = false
  }
}

const focusNames = () => {
  const p = data.value.patterns
  return p.categories.filter((c) => p.focus.includes(c.code))
}
restore()
loadPopular()

// 고른 기간 바로 앞의 같은 길이 기간과 비교
function changeText(rate) {
  const { previous_start: start, previous_end: end } = data.value.patterns
  const before = start ? `바로 전 ${daysBetween(start, end)}일` : '바로 전 기간'
  if (rate === null) return `${before}에는 기록 없음`
  return rate === 0 ? `${before}과 같아요` : `${before}보다 ${percent(Math.abs(rate))} ${rate > 0 ? '더' : '덜'} 썼어요`
}
</script>

<template>
  <PageHeader title="AI 챌린지 추천"
              subtitle="가계부 소비 패턴을 분석해 지킬 만한 챌린지 규칙을 골라 드려요">
    <RouterLink to="/challenges/plan" class="btn btn-outline-secondary"><i class="bi bi-calculator me-1"></i>시뮬레이션</RouterLink>
  </PageHeader>

  <div class="card mb-3"><div class="card-body d-flex flex-wrap justify-content-between align-items-center gap-2">
    <PeriodPicker v-model:start="period.start" v-model:end="period.end" />
    <button type="button" class="btn btn-moi" :disabled="loading" data-test="run" @click="run">
      <span v-if="loading" class="spinner-border spinner-border-sm me-1"></span>
      {{ loading ? '분석하는 중... (최대 1분)' : data ? '다시 추천 받기' : '추천 받기' }}
    </button>
  </div></div>

  <p v-if="error" class="text-danger small">{{ error }}</p>
  <p v-if="!data && !loading" class="small text-secondary">
    '추천 받기'를 누르면 내 가계부에서 줄이기 쉬운 곳을 찾아, 지킬 만한 챌린지 규칙을 골라 드려요.
  </p>

  <template v-if="data">
    <div v-if="data.notice" class="alert small py-2" :class="data.status === 'fallback' ? 'alert-warning' : 'alert-secondary'" data-test="notice">
      <i class="bi bi-info-circle me-1"></i>{{ data.notice }}
    </div>

    <!-- 패턴 요약 -->
    <div class="card mb-3"><div class="card-body">
      <div class="d-flex justify-content-between align-items-center mb-2">
        <h6 class="fw-bold mb-0">소비 패턴 요약</h6>
        <span class="badge" :class="STATUS[data.status].cls" data-test="status">{{ STATUS[data.status].label }}</span>
      </div>
      <p class="mb-3" data-test="summary">{{ data.summary }}
        <small v-if="IS_DEV" class="text-secondary">({{ data.summary_by_ai ? 'AI 요약' : '규칙 요약' }})</small></p>
      <div v-if="data.patterns.count" class="row g-2">
        <div v-for="c in focusNames()" :key="c.code" class="col-md-4">
          <div class="pattern">
            <strong>{{ c.name }}</strong> <span class="text-secondary small">{{ percent(c.share) }} · {{ won(c.amount) }}</span>
            <ul class="small mb-0 ps-3 mt-1">
              <li>결제 {{ c.count }}건 (하루 평균 {{ c.daily_count }}건, {{ c.active_days }}일)</li>
              <li>보통 한 번에 {{ won(c.median_unit) }} · 가장 비쌀 때 {{ won(c.max_unit) }}</li>
              <li>충동 소비 {{ percent(c.impulse_rate) }} · {{ c.top_weekday }}요일 집중 {{ percent(c.top_weekday_share) }}</li>
              <li>{{ changeText(c.change_rate) }}</li>
            </ul>
          </div>
        </div>
      </div>
      <p class="small text-secondary mb-0 mt-2">기준: 내 가계부 {{ data.period.start }} ~ {{ data.period.end }} · 내가 <RouterLink to="/ledger">고정비로 정한 카테고리</RouterLink>는 습관 챌린지 대상에서 빼요.</p>
    </div></div>

    <!-- 추천 카드 -->
    <div v-for="r in data.recommendations" :key="r.candidate_id" class="card mb-3 rec" data-test="recommendation">
      <div class="card-body">
        <div class="d-flex flex-wrap justify-content-between gap-2">
          <div>
            <span class="badge text-bg-light me-1">{{ r.rank }}순위</span>
            <span class="badge text-bg-light">{{ r.category.name }}</span>
            <h5 class="fw-bold mt-2 mb-1">{{ r.rule_text }}</h5>
          </div>
          <div class="text-end">
            <div class="small text-secondary">이 기간 기준 예상 절약액</div>
            <div class="stat-value text-positive" data-test="saving">{{ won(r.saving) }}</div>
            <div class="small text-secondary">{{ won(r.base_cost) }} → {{ won(r.expected_cost) }} · 월 약 {{ won(r.monthly_saving) }}</div>
          </div>
        </div>
        <p class="mt-2 mb-1"><i class="bi me-1" :class="r.ai_written ? 'bi-stars text-moi' : 'bi-list-check'"></i>{{ r.reason }}</p>
        <ul class="small mb-2">
          <li v-for="tip in r.tips" :key="tip">{{ tip }}</li>
        </ul>
        <p class="small text-secondary mb-2">{{ r.assumption }} 예상값이에요.</p>
        <div v-if="r.joinable.length" class="small mb-2">
          참여할 수 있는 모임:
          <RouterLink v-for="j in r.joinable" :key="j.id" :to="{ name: 'challenge', params: { id: j.id } }" class="me-2">
            {{ j.title }} ({{ j.member_count }}명)
          </RouterLink>
        </div>
        <div class="d-flex flex-wrap gap-2">
          <button v-if="creating !== r.candidate_id" type="button" class="btn btn-sm btn-moi" data-test="create" @click="creating = r.candidate_id">
            이 규칙으로 만들기
          </button>
          <RouterLink :to="{ name: 'challenge-plan', query: { category: r.category.id, rule_type: r.rule_type, rule_value: r.rule_value, start: data.period.start, end: data.period.end } }" data-test="adjust" class="btn btn-sm btn-outline-secondary">시뮬레이션에서 조정</RouterLink>
        </div>
        <ChallengeCreatePanel v-if="creating === r.candidate_id" :request="r.request" :rule-text="r.rule_text" @close="creating = null" />
      </div>
    </div>

    <template v-if="data.status === 'insufficient'">
      <p class="small mb-3">기록이 적어도 <RouterLink to="/challenges/plan">시뮬레이션</RouterLink>의 간편 입력으로 절약액을 계산할 수 있어요.</p>
      <template v-if="popularCards.length">
        <h6 class="fw-bold">인기 모임</h6>
        <div class="row g-3 mb-3" data-test="popular">
          <div v-for="c in popularCards" :key="c.id" class="col-md-4"><ChallengeCard :challenge="c" /></div>
        </div>
      </template>
    </template>

    <!-- Agent 실행 단계 (개발 모드에서만) -->
    <details v-if="IS_DEV" class="small text-secondary mb-3" data-test="steps">
      <summary>Agent 실행 단계 {{ data.steps.length }}개 · AI 호출 {{ data.usage.ai_calls }}회 (실행 기록 #{{ data.run_id }})</summary>
      <ol class="mt-2 mb-0">
        <li v-for="(s, i) in data.steps" :key="i">{{ s.label }} <code>{{ s.tool }}</code> {{ s.ok ? '' : '(실패)' }}</li>
      </ol>
    </details>
  </template>
</template>

<style scoped>
.pattern { background: var(--moi-well); border-radius: var(--moi-radius); padding: 0.75rem; height: 100%; }
.rec { border-left: 4px solid var(--moi-primary); }
</style>
