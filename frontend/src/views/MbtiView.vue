<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { analyzeLedger, fetchResults } from '@/api/surveys'
import PeriodPicker from '@/components/PeriodPicker.vue'
import { addDays, dateTime, today } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import PageHeader from '@/components/PageHeader.vue'

const auth = useAuthStore()
const results = ref([])
const period = reactive({ start: addDays(today(), -29), end: today() })
const analyzing = ref(false)
const error = ref('')

async function loadResults() {
  const { data } = await fetchResults()
  results.value = data.results
}

async function analyze() {
  analyzing.value = true
  error.value = ''
  try {
    await analyzeLedger(period.start, period.end)
    await Promise.all([loadResults(), auth.loadMe()])
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    analyzing.value = false
  }
}

onMounted(loadResults)
</script>

<template>
  <PageHeader title="소비 MBTI" icon="bi-person-badge" subtitle="가계부를 AI로 분석하거나 12문항 간이 검사로 나의 소비 성향을 알아봐요" />

  <div class="row g-4 mb-4">
    <div class="col-md-6">
      <div class="card h-100"><div class="card-body">
        <h6 class="fw-bold">가계부로 AI 분석</h6>
        <p class="small text-secondary">선택한 기간의 가계부 기록(카테고리별 금액, 계획·충동 비율)을 AI가 보고 소비 유형을 판단해요. 메모 같은 개인 내용은 보내지 않아요.</p>
        <PeriodPicker v-model:start="period.start" v-model:end="period.end" />
        <button class="btn btn-moi mt-3" :disabled="analyzing" @click="analyze">
          {{ analyzing ? '분석 중...' : 'AI로 분석하기' }}
        </button>
        <p v-if="error" class="text-danger small mt-2 mb-0">{{ error }}</p>
      </div></div>
    </div>
    <div class="col-md-6">
      <div class="card h-100"><div class="card-body">
        <h6 class="fw-bold">간이 검사</h6>
        <p class="small text-secondary">가계부 기록이 아직 적다면, 몇 가지 질문에 답해서 소비 유형을 확인해 보세요.</p>
        <RouterLink to="/mbti/quiz" class="btn btn-outline-secondary">검사 시작</RouterLink>
      </div></div>
    </div>
  </div>

  <div v-if="results.length" class="card mb-4 border-success"><div class="card-body">
    <div class="small text-secondary">최근 결과 · {{ results[0].source_display }}</div>
    <h3 class="fw-bold text-moi mb-1">{{ results[0].spending_type.code }}</h3>
    <h5>{{ results[0].spending_type.name }}</h5>
    <p class="mb-2">{{ results[0].spending_type.summary }}</p>
    <p v-if="results[0].spending_type.description" class="small pre-wrap">{{ results[0].spending_type.description }}</p>
    <p v-if="results[0].reason" class="small bg-light p-2 rounded mb-2">AI 판단 이유: {{ results[0].reason }}</p>
    <RouterLink to="/challenges" class="btn btn-sm btn-moi">어울리는 챌린지 보기</RouterLink>
  </div></div>

  <h6 class="fw-bold">지난 기록</h6>
  <ul class="list-group">
    <li v-for="r in results" :key="r.id" class="list-group-item d-flex justify-content-between">
      <span><strong>{{ r.spending_type.code }}</strong> {{ r.spending_type.name }}
        <span class="badge text-bg-light">{{ r.source_display }}</span>
        <span v-if="r.period_start" class="small text-secondary"> {{ r.period_start }} ~ {{ r.period_end }}</span>
      </span>
      <span class="small text-secondary">{{ dateTime(r.created_at) }}</span>
    </li>
    <li v-if="!results.length" class="list-group-item small text-secondary">아직 결과가 없어요.</li>
  </ul>
</template>
