<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { fetchQuestions, submitQuiz } from '@/api/surveys'
import EmptyState from '@/components/EmptyState.vue'
import { errorMessage } from '@/utils/error'
import PageHeader from '@/components/PageHeader.vue'

const CHOICES = [
  { value: 1, label: '전혀 아니다' },
  { value: 2, label: '아니다' },
  { value: 3, label: '그렇다' },
  { value: 4, label: '매우 그렇다' },
]

const router = useRouter()
const auth = useAuthStore()
const questions = ref([])
const answers = reactive({})
const loaded = ref(false)
const error = ref('')
const loadError = ref('')
const submitting = ref(false)
const done = computed(() => questions.value.length && questions.value.every((q) => answers[q.id]))

async function loadQuestions() {
  loadError.value = ''
  try {
    const { data } = await fetchQuestions()
    questions.value = data.questions
    loaded.value = true
  } catch (e) {
    loadError.value = errorMessage(e, '검사 문항을 불러오지 못했어요.')
  }
}

async function submit() {
  if (submitting.value) return
  submitting.value = true
  error.value = ''
  try {
    await submitQuiz({ ...answers })
    await auth.loadMe()
    router.push('/mbti')
  } catch (e) {
    error.value = errorMessage(e) // 고른 답은 그대로 둠
  } finally {
    submitting.value = false
  }
}

onMounted(loadQuestions)
</script>

<template>
  <PageHeader title="소비 MBTI 간이 검사" icon="bi-ui-checks" subtitle="12문항에 답하면 16가지 소비 유형 중 하나를 알려 드려요. 모이 자체 기준이며 심리검사가 아닙니다." />
  <div v-if="loadError" class="alert alert-warning d-flex justify-content-between align-items-center gap-2">
    <span>{{ loadError }}</span>
    <button type="button" class="btn btn-sm btn-outline-secondary" @click="loadQuestions">다시 시도</button>
  </div>
  <EmptyState v-else-if="loaded && !questions.length" message="검사 문항이 아직 준비되지 않았어요. (관리자 화면에서 축·문항·유형을 추가해 주세요)" />
  <form v-else @submit.prevent="submit">
    <div v-for="(q, i) in questions" :key="q.id" class="card mb-3"><div class="card-body">
      <p class="fw-semibold">{{ i + 1 }}. {{ q.content }}</p>
      <div class="d-flex flex-wrap gap-2">
        <template v-for="c in CHOICES" :key="c.value">
          <input :id="`q${q.id}-${c.value}`" v-model="answers[q.id]" type="radio" class="btn-check" :value="c.value" />
          <label :for="`q${q.id}-${c.value}`" class="btn btn-sm btn-outline-success">{{ c.label }}</label>
        </template>
      </div>
    </div></div>
    <p v-if="error" class="text-danger small">{{ error }}</p>
    <button v-if="questions.length" type="submit" class="btn btn-moi" :disabled="!done || submitting">결과 보기</button>
  </form>
</template>
