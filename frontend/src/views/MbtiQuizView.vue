<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { fetchQuestions, previewQuiz, submitQuiz } from '@/api/surveys'
import EmptyState from '@/components/EmptyState.vue'
import TypeCharacter from '@/components/TypeCharacter.vue'
import { errorMessage } from '@/utils/error'
import { parseTypeDescription } from '@/utils/mbti'
import { keepPendingQuiz } from '@/utils/pendingQuiz'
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
const guestResult = ref(null) // 로그인 전에 본 결과 (저장 안 됨)
const guestSections = computed(() => parseTypeDescription(guestResult.value?.spending_type.description))
const advancing = ref(false) // 답을 고른 뒤 다음 문항으로 넘어가는 잠깐 동안 (이때 '다음' 버튼이 켜졌다 꺼지며 깜빡이지 않게)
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

onMounted(loadQuestions)
onBeforeUnmount(() => clearTimeout(timer))

function choose(value) {
  if (!current.value) return
  answers[current.value.id] = value
  clearTimeout(timer)
  // 답을 고르면 잠깐 보여 준 뒤 다음 문항으로
  if (!isLast.value) {
    advancing.value = true
    timer = setTimeout(next, 220)
  }
}

function next() {
  advancing.value = false
  if (index.value < total.value - 1) index.value += 1
}

function prev() {
  clearTimeout(timer)
  advancing.value = false
  if (index.value > 0) index.value -= 1
}

// 앞 문항에 답해야 다음으로 갈 수 있어 빠진 문항이 생기지 않음. 마지막 문항까지 답하면 제출
async function submit() {
  if (submitting.value || !done.value) return
  submitting.value = true
  error.value = ''
  try {
    if (!auth.isLoggedIn) {
      // 로그인 전: 결과만 계산해 보여 주고, 답은 가입할 때 저장하도록 맡아 둠
      const { data } = await previewQuiz({ ...answers })
      keepPendingQuiz({ ...answers })
      guestResult.value = data
      return
    }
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
  <PageHeader title="소비 MBTI 간이 검사"
              subtitle="모이 자체 기준으로 소비 성향을 나눠 보는 검사예요. 심리검사가 아닙니다." />

  <div v-if="loadError" class="alert alert-warning d-flex justify-content-between align-items-center gap-2">
    <span>{{ loadError }}</span>
    <button type="button" class="btn btn-sm btn-outline-secondary" @click="loadQuestions">다시 시도</button>
  </div>
  <EmptyState v-else-if="loaded && !total" message="검사 문항이 아직 준비되지 않았어요." />

  <!-- 로그인 전 결과: 저장은 가입(또는 로그인)한 뒤 -->
  <div v-else-if="guestResult" class="card quiz" data-test="guest-result"><div class="card-body p-4 text-center">
    <TypeCharacter :code="guestResult.spending_type.code" :name="guestResult.spending_type.name" :size="130" />
    <h3 class="fw-bold mt-3 mb-1">{{ guestResult.spending_type.name }} <span class="letter">{{ guestResult.spending_type.code }}</span></h3>
    <p class="mb-3">{{ guestResult.spending_type.summary }}</p>
    <div v-for="s in guestSections" :key="s.label" class="text-start small mb-2">
      <strong>{{ s.label }}</strong> · {{ s.items.join(', ') }}
    </div>
    <div class="tip text-start my-4">
      <i class="bi bi-info-circle me-1"></i>아직 저장되지 않았어요. 가입하면 이 결과가 내 소비 MBTI로 저장되고 맞는 챌린지를 추천해 드려요.
    </div>
    <div class="d-flex flex-wrap justify-content-center gap-2">
      <RouterLink to="/signup" class="btn btn-moi px-4" data-test="guest-signup">가입하고 결과 저장하기</RouterLink>
      <RouterLink :to="{ name: 'login', query: { quiz: 'save', next: '/mbti' } }" class="btn btn-outline-secondary" data-test="guest-login">
        로그인하고 저장하기
      </RouterLink>
    </div>
  </div></div>

  <!-- 시작 안내 -->
  <div v-else-if="loaded && !started" class="card quiz"><div class="card-body p-4">
    <h5 class="fw-bold mb-3">{{ total }}문항 · 약 {{ minutes }}분</h5>
    <p class="text-secondary mb-3">{{ axes.length }}가지 기준으로 나의 소비 성향을 알아보고, {{ 2 ** axes.length }}가지 캐릭터 중 하나를 찾아 드려요. 기준마다 양쪽을 묻는 문항이 섞여 있어요.</p>
    <ul class="axis-list mb-4">
      <li v-for="a in axes" :key="a.id">
        <span class="text-secondary">{{ a.name }}</span>
        <strong>{{ a.left_label }} <span class="letter">{{ a.left_letter }}</span></strong>
        <span class="text-secondary">↔</span>
        <strong>{{ a.right_label }} <span class="letter">{{ a.right_letter }}</span></strong>
      </li>
    </ul>
    <p v-if="!auth.isLoggedIn" class="small text-secondary" data-test="guest-note">
      <i class="bi bi-person me-1"></i>로그인하지 않아도 검사할 수 있어요. 결과는 가입하면 저장돼요.
      전에 저장한 결과는 <RouterLink :to="{ name: 'login', query: { next: '/mbti' } }" data-test="see-saved">로그인</RouterLink>하면 볼 수 있어요.
    </p>
    <div class="tip mb-4">
      <i class="bi bi-lightbulb me-1"></i>
      '이래야 한다'가 아니라 <strong>최근 몇 달 동안 실제로 어땠는지</strong>를 떠올리며 답해 주세요. 정답은 없어요.
    </div>
    <div class="d-flex flex-wrap align-items-center gap-2">
      <button class="btn btn-moi px-4" @click="started = true">검사 시작</button>
      <RouterLink to="/" class="btn btn-link text-secondary" data-test="skip">건너뛰기</RouterLink>
    </div>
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

    <p v-if="error" class="text-danger small mt-3 mb-0">{{ error }}</p>

    <div class="d-flex justify-content-between mt-4">
      <button class="btn btn-outline-secondary" :disabled="index === 0" @click="prev">
        <i class="bi bi-chevron-left"></i> 이전
      </button>
      <button v-if="isLast" class="btn btn-moi px-4" :disabled="submitting || !done" @click="submit">
        {{ submitting ? '계산 중...' : '결과 보기' }}
      </button>
      <button v-else class="btn btn-outline-secondary" :disabled="advancing || !answers[current.id]" @click="next">
        다음 <i class="bi bi-chevron-right"></i>
      </button>
    </div>
  </div></div>
</template>

<style scoped>
.quiz { max-width: 640px; margin: 0 auto; }
.axis-list { list-style: none; padding: 0; margin: 0; display: grid; gap: 0.5rem; }
.axis-list li { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 0.5rem; }
.axis-list li > span:first-child { width: 9.5rem; }
.letter { color: var(--moi-primary); font-weight: 700; }
.tip { background: var(--moi-primary-soft); color: var(--moi-text-soft); border-radius: var(--moi-radius); padding: 0.75rem 1rem; font-size: 0.875rem; }
.question { font-size: 1.25rem; font-weight: 700; line-height: 1.45; min-height: 3.8rem; margin-bottom: 1.5rem; word-break: keep-all; }
.choices { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 0.5rem; }
.choice {
  display: flex; flex-direction: column; align-items: center; gap: 0.5rem;
  padding: 1rem 0.25rem; min-height: 44px; border: 1.5px solid var(--moi-border); border-radius: var(--moi-radius);
  background: #fff; font-weight: 600; font-size: 0.875rem; color: var(--moi-text); word-break: keep-all;
}
.choice:hover { border-color: var(--moi-primary); }
.choice:focus-visible { outline: 3px solid var(--moi-primary-soft); outline-offset: 1px; }
.choice.on { border-color: var(--moi-primary); background: var(--moi-primary-soft); color: var(--moi-primary); }
.dot { border-radius: 50%; border: 2px solid currentColor; opacity: 0.6; }
.dot.s1, .dot.s4 { width: 22px; height: 22px; }
.dot.s2, .dot.s3 { width: 15px; height: 15px; }
.choice.on .dot { background: currentColor; opacity: 1; }
@media (max-width: 575px) {
  .axis-list li > span:first-child { width: 100%; font-size: 0.875rem; }
  .choices { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
