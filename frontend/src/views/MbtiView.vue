<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { analyzeLedger, fetchQuestions, fetchResults, fetchTypes } from '@/api/surveys'
import { fetchRecommendations } from '@/api/challenges'
import ChallengeCard from '@/components/ChallengeCard.vue'
import AxisBars from '@/components/AxisBars.vue'
import PeriodPicker from '@/components/PeriodPicker.vue'
import Pagination from '@/components/Pagination.vue'
import TypeCharacter from '@/components/TypeCharacter.vue'
import { addDays, dateTime, today } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import { parseTypeDescription } from '@/utils/mbti'
import PageHeader from '@/components/PageHeader.vue'
import { useLoader } from '@/composables/useLoader'

const SECTION_ICONS = { 강점: 'bi-hand-thumbs-up', '주의할 점': 'bi-exclamation-circle', '추천 챌린지': 'bi-flag' }

const auth = useAuthStore()
const page = ref(1)
const results = ref({ results: [], next: null, previous: null, count: 0 })
const latest = ref(null) // 가장 최근 결과 (첫 쪽의 첫 항목, 다른 쪽을 봐도 유지)
const axes = ref([])
const types = ref([])
const questionCount = ref(0)
const recommended = ref([]) // 결과 아래에서 바로 참여할 수 있는 챌린지 3개
const period = reactive({ start: addDays(today(), -29), end: today() })
const analyzing = ref(false)
const error = ref('')
const { error: listError, run } = useLoader('지난 기록을 불러오지 못했어요.')

const sections = computed(() => parseTypeDescription(latest.value?.spending_type.description))
const myCode = computed(() => auth.user?.spending_type?.code || latest.value?.spending_type.code || '')

async function loadResults() {
  const res = await run(() => fetchResults({ page: page.value }))
  if (!res) return
  results.value = res.data
  if (page.value === 1) {
    latest.value = res.data.results[0] ?? null
    if (latest.value && !recommended.value.length) loadRecommended()
  }
}

// 추천은 실패해도 결과 화면은 그대로 (최근 30일 많이 쓴 카테고리 기준, 서버가 고름)
async function loadRecommended() {
  try {
    recommended.value = (await fetchRecommendations(3)).data
  } catch {
    recommended.value = []
  }
}

async function analyze() {
  if (analyzing.value) return
  analyzing.value = true
  error.value = ''
  try {
    await analyzeLedger(period.start, period.end)
    if (page.value === 1) await Promise.all([loadResults(), auth.loadMe()])
    else {
      page.value = 1 // watch 가 다시 불러옴
      await auth.loadMe()
    }
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    analyzing.value = false
  }
}

watch(page, loadResults, { immediate: true })

// 축 막대·문항 수·유형 모아보기는 실패해도 나머지 화면은 그대로 보여 줌
async function loadExtras() {
  const [q, t] = await Promise.allSettled([fetchQuestions(), fetchTypes()])
  if (q.status === 'fulfilled') {
    axes.value = q.value.data.axes
    questionCount.value = q.value.data.questions.length
  }
  if (t.status === 'fulfilled') types.value = Array.isArray(t.value.data) ? t.value.data : t.value.data.results || []
}

loadExtras()
</script>

<template>
  <PageHeader title="소비 MBTI" icon="bi-person-badge" subtitle="가계부를 AI로 분석하거나 간이 검사로 나의 소비 성향을 알아봐요" />

  <!-- 최근 결과 -->
  <div v-if="latest" class="card mb-4 result-card"><div class="card-body p-4">
    <div class="d-flex flex-wrap gap-4 align-items-center">
      <TypeCharacter :code="latest.spending_type.code" :name="latest.spending_type.name" :size="150" />
      <div class="flex-grow-1 result-head">
        <div class="small text-secondary">최근 결과 · {{ latest.source_display }}</div>
        <div class="d-flex align-items-baseline gap-2 flex-wrap">
          <h2 class="fw-bold mb-0">{{ latest.spending_type.name }}</h2>
          <span class="code">{{ latest.spending_type.code }}</span>
        </div>
        <p class="mt-2 mb-3">{{ latest.spending_type.summary }}</p>
        <AxisBars v-if="latest.axis_scores && axes.length" :axes="axes"
                  :scores="latest.axis_scores" :code="latest.spending_type.code" />
      </div>
    </div>
    <p v-if="latest.reason" class="small bg-light p-2 rounded mt-3 mb-0">AI 판단 이유: {{ latest.reason }}</p>
    <div v-if="sections.length" class="row g-3 mt-1">
      <div v-for="s in sections" :key="s.label" class="col-md-4">
        <div class="section h-100" :class="{ challenge: s.label === '추천 챌린지' }">
          <div class="fw-bold mb-1"><i class="bi me-1" :class="SECTION_ICONS[s.label] || 'bi-dot'"></i>{{ s.label }}</div>
          <ul class="mb-0">
            <li v-for="item in s.items" :key="item">{{ item }}</li>
          </ul>
        </div>
      </div>
    </div>
    <!-- 결과에서 바로 실천으로: 지금 참여할 수 있는 챌린지 -->
    <template v-if="recommended.length">
      <div class="d-flex flex-wrap align-items-baseline gap-2 mt-4 mb-2">
        <h6 class="fw-bold mb-0" data-test="recommended">나에게 맞는 추천 챌린지</h6>
        <span class="small text-secondary">최근 30일 소비 기록과 소비 MBTI 기준</span>
      </div>
      <div class="row g-3">
        <div v-for="c in recommended" :key="c.id" class="col-md-4">
        <ChallengeCard :challenge="c" />
        <p v-if="c.reason" class="small text-secondary mt-1 mb-0" data-test="recommend-reason"><i class="bi bi-lightbulb me-1"></i>{{ c.reason }}</p>
      </div>
      </div>
    </template>
    <div class="d-flex flex-wrap gap-2 mt-3">
      <RouterLink to="/challenges" class="btn" :class="recommended.length ? 'btn-outline-secondary' : 'btn-moi'">챌린지 더 보기</RouterLink>
    </div>
  </div></div>

  <div class="row g-4 mb-4">
    <div class="col-md-6">
      <div class="card h-100"><div class="card-body">
        <h6 class="fw-bold">가계부로 AI 분석</h6>
        <p class="small text-secondary">선택한 기간의 가계부 기록(카테고리별 금액, 계획·충동 비율)을 AI가 보고 소비 유형을 판단해요. 메모 같은 개인 내용은 보내지 않아요.</p>
        <PeriodPicker v-model:start="period.start" v-model:end="period.end" />
        <button type="button" class="btn btn-moi mt-3" :disabled="analyzing" @click="analyze">
          {{ analyzing ? '분석 중...' : 'AI로 분석하기' }}
        </button>
        <p v-if="error" class="text-danger small mt-2 mb-0">{{ error }}</p>
      </div></div>
    </div>
    <div class="col-md-6">
      <div class="card h-100"><div class="card-body">
        <h6 class="fw-bold">간이 검사</h6>
        <p class="small text-secondary">가계부 기록이 아직 적다면, <template v-if="questionCount">{{ questionCount }}개 </template>질문에 답해서 소비 유형을 확인해 보세요.</p>
        <RouterLink to="/mbti/quiz" class="btn btn-outline-secondary">검사 시작</RouterLink>
      </div></div>
    </div>
  </div>

  <!-- 유형 모아보기 -->
  <template v-if="types.length">
    <h6 class="fw-bold">{{ types.length }}가지 소비 유형</h6>
    <div class="type-grid mb-4">
      <div v-for="t in types" :key="t.code" class="card type-card" :class="{ mine: t.code === myCode }">
        <div class="card-body text-center p-3">
          <TypeCharacter :code="t.code" :name="t.name" :size="96" />
          <div class="small text-secondary mt-2">{{ t.code }}<span v-if="t.code === myCode" class="badge badge-primary-soft ms-1">나</span></div>
          <div class="fw-bold">{{ t.name }}</div>
          <p class="small text-secondary mb-0 mt-1">{{ t.summary }}</p>
        </div>
      </div>
    </div>
  </template>

  <h6 class="fw-bold">지난 기록</h6>
  <p v-if="listError" class="text-danger small">{{ listError }}</p>
  <ul class="list-group">
    <li v-for="r in results.results" :key="r.id" class="list-group-item d-flex justify-content-between align-items-center gap-2">
      <span class="d-flex align-items-center gap-2">
        <TypeCharacter :code="r.spending_type.code" :name="r.spending_type.name" :size="36" />
        <span><strong>{{ r.spending_type.name }}</strong> <span class="small text-secondary">{{ r.spending_type.code }}</span>
          <span class="badge text-bg-light ms-1">{{ r.source_display }}</span>
          <span v-if="r.period_start" class="small text-secondary"> {{ r.period_start }} ~ {{ r.period_end }}</span>
        </span>
      </span>
      <span class="small text-secondary text-nowrap">{{ dateTime(r.created_at) }}</span>
    </li>
    <li v-if="!results.results.length && !listError" class="list-group-item small text-secondary">아직 결과가 없어요. 간이 검사로 나의 캐릭터를 찾아보세요.</li>
  </ul>
  <Pagination :page="page" :has-next="!!results.next" :has-prev="!!results.previous" @change="(p) => (page = p)" />
</template>

<style scoped>
.result-card { border-color: var(--moi-primary-soft); }
.result-head { min-width: 260px; }
.code { font-weight: 800; color: var(--moi-primary); letter-spacing: 0.08em; }
.section { background: #f6f8fb; border-radius: 12px; padding: 0.9rem 1rem; font-size: 0.9rem; }
.section ul { padding-left: 1.1rem; }
.section.challenge { background: var(--moi-primary-soft); }
.section.challenge .fw-bold { color: var(--moi-primary); }
/* 8유형이 4 + 4로 나뉘게 (좁으면 2개씩) */
.type-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.75rem; }
@media (min-width: 768px) { .type-grid { grid-template-columns: repeat(4, 1fr); } }
.type-card.mine { border-color: var(--moi-primary); box-shadow: 0 0 0 2px var(--moi-primary-soft); }
.type-card p { word-break: keep-all; }
</style>
