<script setup>
// 시뮬레이션에서 고른 규칙으로 챌린지 만들기. 예상 절약액은 서버가 계산합니다.
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { createChallenge, previewRule } from '@/api/challenges'
import { addDays, today, won } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import FormAlert from '@/components/FormAlert.vue'
import { useLoader } from '@/composables/useLoader'

const props = defineProps({
  // 시뮬레이션 요청 본문 (category, start, end, rule_type, rule_value, quick?)
  request: { type: Object, required: true },
  ruleText: { type: String, required: true },
})
const emit = defineEmits(['close'])
const DAYS = [7, 14, 30]
const MAX_TITLE = 50

const router = useRouter()
const title = ref(props.ruleText.slice(0, MAX_TITLE))
const team = ref(true)
const days = ref(14)
const saving = ref(null)
const submitting = ref(false)
const error = ref('')
const { error: savingError, run } = useLoader('예상 절약액을 계산하지 못했어요.')

const startOn = today()
const endOn = () => addDays(startOn, days.value - 1)

async function loadSaving() {
  saving.value = null
  const res = await run(() => previewRule({ ...props.request, challenge_days: days.value }))
  if (res) saving.value = res.data.result.challenge_saving
}

async function submit() {
  if (submitting.value) return
  const name = title.value.trim()
  if (!name) {
    error.value = '챌린지 이름을 입력해 주세요.'
    return
  }
  submitting.value = true
  error.value = ''
  try {
    const { data } = await createChallenge({
      title: name,
      category: props.request.category,
      rule_type: props.request.rule_type,
      rule_value: props.request.rule_value,
      start_on: startOn,
      end_on: endOn(),
      is_solo: !team.value,
      is_recruiting: team.value,
      max_members: team.value ? null : 1,
    })
    // 규칙 챌린지는 오늘부터 기록하므로 성공 캘린더로 바로 보냄
    router.push({ name: 'challenge', params: { id: data.id }, query: { tab: 'calendar' } })
  } catch (e) {
    error.value = errorMessage(e, '챌린지를 만들지 못했어요.')
  } finally {
    submitting.value = false
  }
}

watch(days, loadSaving, { immediate: true })
</script>

<template>
  <form class="create card border-success mt-3" novalidate @submit.prevent="submit">
    <div class="card-body">
      <div class="d-flex justify-content-between align-items-center mb-2">
        <h6 class="fw-bold mb-0">이 목표로 챌린지 만들기</h6>
        <button type="button" class="btn-close" aria-label="닫기" @click="emit('close')"></button>
      </div>
      <p class="small text-secondary mb-3">{{ ruleText }} · 오늘부터 매일 기록</p>

      <label class="form-label" for="challenge-title">챌린지 이름</label>
      <input id="challenge-title" v-model="title" class="form-control mb-3" :maxlength="MAX_TITLE" required />

      <div class="form-label">참여 방식</div>
      <div class="btn-group w-100 mb-3" role="group" aria-label="참여 방식">
        <button type="button" class="btn" :class="team ? 'btn-moi' : 'btn-outline-secondary'" @click="team = true">함께하기</button>
        <button type="button" class="btn" :class="!team ? 'btn-moi' : 'btn-outline-secondary'" @click="team = false">혼자 하기</button>
      </div>

      <div class="form-label">기간</div>
      <div class="btn-group w-100 mb-3" role="group" aria-label="기간">
        <button v-for="d in DAYS" :key="d" type="button" class="btn" :class="days === d ? 'btn-moi' : 'btn-outline-secondary'"
                @click="days = d">{{ d }}일</button>
      </div>

      <div class="summary-box small mb-3">
        <div>{{ startOn }} ~ {{ endOn() }} ({{ days }}일)</div>
        <div v-if="savingError" class="text-danger">{{ savingError }}</div>
        <div v-else>예상 절약액 <strong class="text-positive" data-test="challenge-saving">{{ saving === null ? '계산 중...' : `약 ${won(saving)}` }}</strong>
          <span class="text-secondary"> · 조회 기간의 하루 평균을 적용한 예상값</span></div>
      </div>

      <FormAlert :message="error" />
      <button type="submit" class="btn btn-moi w-100" :disabled="submitting">{{ submitting ? '만드는 중...' : '챌린지 시작하기' }}</button>
    </div>
  </form>
</template>

<style scoped>
.summary-box { background: var(--moi-well); border-radius: var(--moi-radius); padding: 0.7rem 0.85rem; }
</style>
