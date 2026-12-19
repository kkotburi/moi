<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { fetchQuestions, submitQuiz } from '@/api/surveys'
import EmptyState from '@/components/EmptyState.vue'
import { errorMessage } from '@/utils/error'
import PageHeader from '@/components/PageHeader.vue'

// 가운데(보통이다)가 없는 4단계: 늘 한쪽으로 기울게 해서 유형이 흐려지지 않게 함
const CHOICES = [
  { value: 1, label: '전혀 아니다' },
  { value: 2, label: '아니다' },
  { value: 3, label: '그렇다' },
  { value: 4, label: '매우 그렇다' },
]
const SECONDS_PER_QUESTION = 7

const router = useRouter()
const auth = useAuthStore()
const axes = ref([])
const questions = ref([])
const answers = reactive({})
const loaded = ref(false)
const started = ref(false)
const index = ref(0)
const submitting = ref(false)
const error = ref('')
const loadError = ref('')
let timer = null

const total = computed(() => questions.value.length)
const current = computed(() => questions.value[index.value])
const answeredCount = computed(() => questions.value.filter((q) => answers[q.id]).length)
const done = computed(() => total.value > 0 && answeredCount.value === total.value)
const isLast = computed(() => index.value === total.value - 1)
const minutes = computed(() => Math.max(1, Math.round((total.value * SECONDS_PER_QUESTION) / 60)))

async function loadQuestions() {
  loadError.value = ''
  try {
    const { data } = await fetchQuestions()
    axes.value = data.axes
    questions.value = data.questions
    loaded.value = true
  } catch (e) {
    loadError.value = errorMessage(e, '검사 문항을 불러오지 못했어요.')
  }
}

onMounted(() => {
  loadQuestions()
  window.addEventListener('keydown', onKey)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  clearTimeout(timer)
})

function choose(value) {
  if (!current.value) return
  answers[current.value.id] = value
  clearTimeout(timer)
  // 답을 고르면 잠깐 보여 준 뒤 다음 문항으로
  if (!isLast.value) timer = setTimeout(next, 220)
}

function next() {
  if (index.value < total.value - 1) index.value += 1
}

function prev() {
  clearTimeout(timer)
  if (index.value > 0) index.value -= 1
}

function onKey(e) {
  if (!started.value || submitting.value || e.target.closest?.('input, textarea')) return
  const n = Number(e.key)
  if (n >= 1 && n <= CHOICES.length) choose(n)
  else if (e.key === 'ArrowLeft') prev()
  else if (e.key === 'ArrowRight' && current.value && answers[current.value.id]) next()
}

async function submit() {
  if (submitting.value) return
  if (!done.value) {
    // 빠뜨린 문항으로 이동
    index.value = questions.value.findIndex((q) => !answers[q.id])
    return
  }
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

</script>

<template>
  <PageHeader title="소비 MBTI 간이 검사" icon="bi-ui-checks"
              subtitle="모이 자체 기준으로 소비 성향을 나눠 보는 검사예요. 심리검사가 아닙니다." />

  <div v-if="loadError" class="alert alert-warning d-flex justify-content-between align-items-center gap-2">
    <span>{{ loadError }}</span>
    <button type="button" class="btn btn-sm btn-outline-secondary" @click="loadQuestions">다시 시도</button>
  </div>
  <EmptyState v-else-if="loaded && !total" message="검사 문항이 아직 준비되지 않았어요. (관리자 화면에서 축·문항·유형을 추가해 주세요)" />

  <!-- 시작 안내 -->
  <div v-else-if="loaded && !started" class="card quiz"><div class="card-body p-4">
    <h5 class="fw-bold mb-3">{{ total }}문항 · 약 {{ minutes }}분</h5>
    <p class="text-secondary mb-3">{{ axes.length }}가지 기준으로 나의 소비 성향을 알아보고, {{ 2 ** axes.length }}가지 캐릭터 중 하나를 찾아 드려요. 기준마다 양쪽을 묻는 문항이 같은 수로 섞여 있어요.</p>
    <ul class="axis-list mb-4">
      <li v-for="a in axes" :key="a.id">
        <span class="text-secondary">{{ a.name }}</span>
        <strong>{{ a.left_label }} <span class="letter">{{ a.left_letter }}</span></strong>
        <span class="text-secondary">↔</span>
        <strong>{{ a.right_label }} <span class="letter">{{ a.right_letter }}</span></strong>
      </li>
    </ul>
    <div class="tip mb-4">
      <i class="bi bi-lightbulb me-1"></i>
      '이래야 한다'가 아니라 <strong>최근 몇 달 동안 실제로 어땠는지</strong>를 떠올리며 답해 주세요. 정답은 없어요.
    </div>
    <button class="btn btn-moi px-4" @click="started = true">검사 시작</button>
  </div></div>

  <!-- 문항 -->
  <div v-else-if="current" class="card quiz"><div class="card-body p-4">
    <div class="d-flex justify-content-between small text-secondary mb-2">
      <span>{{ index + 1 }} / {{ total }}</span>
      <span>{{ answeredCount }}개 답함</span>
    </div>
    <div class="progress mb-4" style="height: 6px" role="progressbar" :aria-valuenow="answeredCount" :aria-valuemax="total">
      <div class="progress-bar" :style="{ width: `${(answeredCount / total) * 100}%` }"></div>
    </div>

    <p class="question">{{ current.content }}</p>

    <div class="choices" role="radiogroup" :aria-label="current.content">
      <button v-for="c in CHOICES" :key="c.value" type="button" role="radio"
              class="choice" :class="{ on: answers[current.id] === c.value }"
              :aria-checked="answers[current.id] === c.value" @click="choose(c.value)">
        <span class="dot" :class="`s${c.value}`"></span>{{ c.label }}
      </button>
    </div>
    <p class="small text-secondary mt-2 mb-0 d-none d-md-block">키보드 1~4로 고르고, ← → 로 이동할 수 있어요.</p>

    <p v-if="error" class="text-danger small mt-3 mb-0">{{ error }}</p>

    <div class="d-flex justify-content-between mt-4">
      <button class="btn btn-outline-secondary" :disabled="index === 0" @click="prev">
        <i class="bi bi-chevron-left"></i> 이전
      </button>
      <button v-if="isLast" class="btn btn-moi px-4" :disabled="submitting || !answers[current.id]" @click="submit">
        {{ submitting ? '계산 중...' : done ? '결과 보기' : '빠진 문항으로' }}
      </button>
      <button v-else class="btn btn-outline-secondary" :disabled="!answers[current.id]" @click="next">
        다음 <i class="bi bi-chevron-right"></i>
      </button>
    </div>
  </div></div>
</template>

<style scoped>
.quiz { max-width: 640px; margin: 0 auto; }
.axis-list { list-style: none; padding: 0; margin: 0; display: grid; gap: 0.5rem; }
.axis-list li { display: flex; flex-wrap: wrap; align-items: center; gap: 0.1rem 0.6rem; }
.axis-list li > span:first-child { width: 9.5rem; }
.letter { color: var(--moi-primary); font-weight: 800; }
.tip { background: var(--moi-primary-soft); color: #2b3a55; border-radius: 12px; padding: 0.8rem 1rem; font-size: 0.92rem; }
.question { font-size: 1.3rem; font-weight: 700; line-height: 1.45; min-height: 3.8rem; margin-bottom: 1.5rem; word-break: keep-all; }
.choices { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0.5rem; }
.choice {
  display: flex; flex-direction: column; align-items: center; gap: 0.5rem;
  padding: 0.9rem 0.3rem; min-height: 44px; border: 1.5px solid var(--moi-border); border-radius: 12px;
  background: #fff; font-weight: 600; font-size: 0.9rem; color: var(--moi-text); word-break: keep-all;
}
.choice:hover { border-color: var(--moi-primary); }
.choice:focus-visible { outline: 3px solid var(--moi-primary-soft); outline-offset: 1px; }
.choice.on { border-color: var(--moi-primary); background: var(--moi-primary-soft); color: var(--moi-primary); }
.dot { border-radius: 50%; border: 2px solid currentColor; opacity: 0.6; }
.dot.s1, .dot.s4 { width: 22px; height: 22px; }
.dot.s2, .dot.s3 { width: 15px; height: 15px; }
.choice.on .dot { background: currentColor; opacity: 1; }
@media (max-width: 575px) {
  .axis-list li > span:first-child { width: 100%; font-size: 0.85rem; }
  .choices { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
