<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { createChallenge, fetchChallenge, updateChallenge } from '@/api/challenges'
import { fetchCategories } from '@/api/ledger'
import { addDays, daysBetween, today } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import { formProblem } from '@/utils/formCheck'
import FormAlert from '@/components/FormAlert.vue'
import PageHeader from '@/components/PageHeader.vue'
import { MAX_AMOUNT, MAX_CHALLENGE_DAYS, MAX_DESCRIPTION_LENGTH, MAX_MEMBERS, MAX_TARGET_COUNT } from '@/utils/limits'

const route = useRoute()
const router = useRouter()
const isEdit = !!route.params.id
const categories = ref([])
const categoryError = ref(false) // 카테고리 목록을 못 불러오면 고를 수 없으니 저장을 막고 다시 시도 안내
const ruleText = ref('') // 규칙 챌린지면 규칙 문구 (규칙이 목표라 카테고리·목표를 못 바꿈)
const locked = ref(false) // 기록이 있는 챌린지: 성공 판정 기준(카테고리·시작일·목표)을 못 바꿈
const goalRequired = ref(true) // 목표 없이 만든 예전 챌린지만 비워 둘 수 있음
const legacyAll = ref(false) // 예전 '전체'(카테고리 없음) 챌린지를 수정하는 중
const error = ref('')
const submitting = ref(false)
// 수정할 챌린지를 다 불러오기 전에는 저장 버튼을 막음 (기본값으로 덮어쓰지 않게)
const ready = ref(!isEdit)
const loadError = ref('')
const limitMembers = ref(false) // 정원: 기본은 '제한 없음', '인원 정하기'를 골라야 숫자 칸을 쓸 수 있음
const minStart = isEdit ? undefined : today() // 새로 만들 때만 시작일을 오늘 이후로 (이미 시작한 챌린지 수정은 막지 않음)
// 목표는 금액과 횟수 중 하나 (12/19 회의). 횟수는 하루·일주일·기간 전체 기준
const goalType = ref('amount')
const COUNT_UNITS = [
  { value: 'day', label: '하루', prefix: '하루' },
  { value: 'week', label: '일주일', prefix: '일주일에' },
  { value: 'total', label: '기간 전체', prefix: '기간 동안' },
]
const countPrefix = computed(() => COUNT_UNITS.find((u) => u.value === form.target_count_unit)?.prefix || '')

// 양식: 제목, 카테고리, 무엇을, 얼마동안, 얼마나, 모임 설정
const form = reactive({
  title: '', category: '', what: '', description: '',
  start_on: today(), days: 14,
  target_amount: null, target_text: '', target_count: null, target_count_unit: 'week',
  max_members: null, is_recruiting: true, is_solo: false,
})
// 혼자 하던 챌린지를 함께하기로 바꾸면 그동안 쓴 게시판 글이 공개된다고 알림 (12/19 회의 만들기 13)
const wasSolo = ref(false)
const soloPostCount = ref(0)
const goingPublic = computed(() => isEdit && wasSolo.value && !form.is_solo)
// 혼자 하기는 '모집 안 함'으로 저장돼 있으므로, 함께하기로 바꾸면 모집을 켬 (끄고 싶으면 아래 스위치로)
watch(() => form.is_solo, (solo) => { if (!solo && goingPublic.value) form.is_recruiting = true })
const endOn = computed(() => addDays(form.start_on, Math.max(1, Number(form.days) || 1) - 1))

async function loadChallenge() {
  loadError.value = ''
  try {
    const { data } = await fetchChallenge(route.params.id)
    wasSolo.value = data.is_solo
    soloPostCount.value = data.post_count || 0
    Object.assign(form, {
      title: data.title, category: data.category ?? '', what: data.what, description: data.description,
      start_on: data.start_on, days: daysBetween(data.start_on, data.end_on),
      target_amount: data.target_amount, target_text: data.target_text,
      target_count: data.target_count, target_count_unit: data.target_count_unit || 'week',
      max_members: data.max_members, is_recruiting: data.is_recruiting, is_solo: data.is_solo,
    })
    limitMembers.value = !data.is_solo && !!data.max_members
    goalType.value = data.target_count !== null && data.target_count !== undefined ? 'count' : 'amount'
    legacyAll.value = data.category === null
    ruleText.value = data.rule_type ? data.rule_text : ''
    locked.value = !!data.has_logs && !legacyAll.value
    goalRequired.value = !!data.has_calendar
    ready.value = true
  } catch (e) {
    loadError.value = errorMessage(e, '수정할 챌린지를 불러오지 못했어요.')
  }
}

async function loadCategories() {
  categoryError.value = false
  try {
    categories.value = (await fetchCategories()).data
  } catch {
    categoryError.value = true
  }
}

onMounted(() => {
  if (isEdit) loadChallenge()
  loadCategories()
})

async function submit(event) {
  if (!ready.value || submitting.value) return
  error.value = formProblem(event.target)
  if (error.value) return
  if (!form.category) {
    error.value = '카테고리를 골라 주세요.'
    return
  }
  const { days, target_amount, target_count, target_count_unit, ...rest } = form
  const hasCount = goalType.value === 'count' && target_count !== null && target_count !== ''
  const amount = goalType.value === 'amount' ? (target_amount || null) : null
  if (!ruleText.value && goalRequired.value && !hasCount && !amount) {
    error.value = goalType.value === 'count' ? '목표 횟수를 적어 주세요.' : '목표 금액을 적어 주세요.'
    return
  }
  const body = {
    ...rest,
    end_on: endOn.value,
    // 고른 목표 하나만 보냄 (다른 쪽은 비움). 규칙 챌린지는 규칙이 목표라 보내지 않음
    ...(ruleText.value ? {} : {
      target_amount: amount,
      target_count: hasCount ? target_count : null,
      target_count_unit: hasCount ? target_count_unit : '',
    }),
    // 혼자 하기는 서버가 모집 안 함·정원 1명으로 저장함. 혼자 → 함께로 바꿀 때 정원 1명이 남지 않게 비움
    max_members: rest.is_solo ? 1 : (limitMembers.value && rest.max_members > 1 ? rest.max_members : null),
    is_recruiting: rest.is_solo ? false : rest.is_recruiting,
  }
  submitting.value = true
  error.value = ''
  try {
    const { data } = isEdit ? await updateChallenge(route.params.id, body) : await createChallenge(body)
    router.push({ name: 'challenge', params: { id: data.id } })
  } catch (e) {
    error.value = errorMessage(e) // 입력한 내용은 그대로 둠
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="row justify-content-center">
    <div class="col-lg-7">
      <PageHeader :title="isEdit ? '챌린지 수정' : '챌린지 만들기'" icon="bi-flag"
                  subtitle="무엇을, 얼마동안, 얼마나 아낄지 정하고 함께할 사람을 모아요" />
      <div v-if="loadError" class="alert alert-warning d-flex justify-content-between align-items-center gap-2">
        <span>{{ loadError }}</span>
        <button type="button" class="btn btn-sm btn-outline-secondary" @click="loadChallenge">다시 시도</button>
      </div>
      <div class="row g-4">
        <form class="col-12" novalidate @submit.prevent="submit">
          <div class="card mb-3"><div class="card-body">
            <div class="section-title"><span>1</span>기본 정보</div>
            <label class="form-label" for="ch-title">제목</label>
            <input id="ch-title" v-model="form.title" class="form-control mb-3" maxlength="50" placeholder="예: 한 달 카페 3만 원으로 살기" required data-label="제목" />
            <div class="row g-2">
              <div class="col-sm-5">
                <label class="form-label" for="ch-category">카테고리</label>
                <!-- 카테고리는 반드시 하나 (12/19 회의). 목록 위의 '전체' 칩은 거르기용이라 여기에는 없음 -->
                <select id="ch-category" v-model="form.category" class="form-select" required data-label="카테고리" :disabled="!!ruleText || locked" data-test="category">
                  <option value="" disabled>카테고리를 골라 주세요</option>
                  <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
                </select>
                <p v-if="categoryError" class="small text-danger mt-1 mb-0" data-test="category-error">
                  카테고리를 불러오지 못했어요. <button type="button" class="btn btn-link btn-sm p-0 align-baseline" @click="loadCategories">다시 시도</button>
                </p>
                <p v-else-if="legacyAll && !form.category" class="small text-secondary mt-1 mb-0" data-test="legacy-all">
                  예전에 '전체'로 만든 챌린지예요. 카테고리를 골라야 저장돼요.
                </p>
              </div>
              <div class="col-sm-7">
                <label class="form-label" for="ch-what">무엇을</label>
                <input id="ch-what" v-model="form.what" class="form-control" maxlength="100" placeholder="예: 카페 음료 구매" required data-label="'무엇을' 칸" />
              </div>
            </div>
            <label class="form-label mt-3" for="ch-description">설명</label>
            <textarea id="ch-description" v-model="form.description" class="form-control" rows="3" :maxlength="MAX_DESCRIPTION_LENGTH" placeholder="인증 방법, 규칙 등을 적어 주세요"></textarea>
            <div class="form-text text-end">{{ form.description.length.toLocaleString() }} / {{ MAX_DESCRIPTION_LENGTH.toLocaleString() }}자</div>
          </div></div>

          <div class="card mb-3"><div class="card-body">
            <div class="section-title"><span>2</span>얼마동안 · 얼마나</div>
            <div class="row g-2 mb-3">
              <div class="col-sm-6">
                <label class="form-label" for="ch-start">시작일</label>
                <input id="ch-start" v-model="form.start_on" type="date" class="form-control" :min="minStart" :disabled="locked" required data-label="시작일" data-test="start-on" />
              </div>
              <div class="col-sm-6">
                <label class="form-label" for="ch-days">기간</label>
                <div class="input-group">
                  <input id="ch-days" v-model.number="form.days" type="number" min="1" :max="MAX_CHALLENGE_DAYS" class="form-control" required data-label="기간" />
                  <span class="input-group-text">일</span>
                </div>
              </div>
            </div>
            <div class="chips mb-3">
              <button v-for="d in [7, 14, 30, 60]" :key="d" type="button" class="chip" :class="{ active: form.days === d }" @click="form.days = d">{{ d }}일</button>
            </div>
            <div v-if="ruleText" class="alert alert-secondary small py-2 mb-0" data-test="rule-goal">
              <div>목표 <strong>{{ ruleText }}</strong></div>
              규칙으로 만든 챌린지라 카테고리와 목표는 바꿀 수 없어요. 다른 목표가 필요하면 새로 만들어 주세요.
            </div>
            <template v-else>
            <label class="form-label">목표 <small class="text-secondary">(금액과 횟수 중 하나, 성공 캘린더의 기준)</small></label>
            <div class="chips mb-2" data-test="goal-type">
              <button type="button" class="chip" :class="{ active: goalType === 'amount' }" :disabled="locked" data-test="goal-amount" @click="goalType = 'amount'">금액</button>
              <button type="button" class="chip" :class="{ active: goalType === 'count' }" :disabled="locked" data-test="goal-count" @click="goalType = 'count'">횟수</button>
            </div>
            <div v-if="goalType === 'amount'" class="row g-2">
              <div class="col-sm-6">
                <div class="input-group">
                  <span class="input-group-text">기간 동안</span>
                  <input v-model.number="form.target_amount" type="number" min="100" :max="MAX_AMOUNT" step="100" class="form-control" placeholder="30000" :required="goalRequired" data-label="목표 금액" :disabled="locked" data-test="target-amount" />
                  <span class="input-group-text">원</span>
                </div>
              </div>
            </div>
            <div v-else>
              <div class="chips mb-2" data-test="count-unit">
                <button v-for="u in COUNT_UNITS" :key="u.value" type="button" class="chip" :class="{ active: form.target_count_unit === u.value }"
                        :disabled="locked" :data-test="`unit-${u.value}`" @click="form.target_count_unit = u.value">{{ u.label }}</button>
              </div>
              <div class="row g-2">
                <div class="col-sm-6">
                  <div class="input-group">
                    <span class="input-group-text">{{ countPrefix }}</span>
                    <input v-model.number="form.target_count" type="number" min="0" :max="MAX_TARGET_COUNT" step="1" class="form-control" placeholder="3" :required="goalRequired" data-label="목표 횟수" :disabled="locked" data-test="target-count" />
                    <span class="input-group-text">회 이하</span>
                  </div>
                </div>
              </div>
            </div>
            </template>
            <p v-if="locked" class="small text-secondary mt-2 mb-0" data-test="locked-note">
              <i class="bi bi-lock me-1"></i>이미 기록이 있어서 {{ ruleText ? '시작일은' : '카테고리·시작일·목표는' }} 바꿀 수 없어요. 바꾸면 지난 성공·실패가 달라져요.
            </p>
          </div></div>

          <div class="card mb-3"><div class="card-body">
            <div class="section-title"><span>3</span>모임 설정</div>
            <div class="form-check form-switch mb-3">
              <input id="solo" v-model="form.is_solo" type="checkbox" class="form-check-input" />
              <label for="solo" class="form-check-label">혼자 하기 <small class="text-secondary">(모집하지 않고, 게시판 글은 혼자 하는 동안 나만 봐요)</small></label>
            </div>
            <!-- 혼자 하기를 켜거나 정원을 바꿔도 화면이 밀리지 않게, 칸을 숨기지 않고 못 쓰게만 함 -->
            <div class="row g-2 members" :class="{ off: form.is_solo }" data-test="member-settings">
              <div class="col-sm-6">
                <label class="form-label" for="ch-max-members">정원</label>
                <div class="chips mb-2" data-test="member-limit">
                  <button type="button" class="chip" :class="{ active: !limitMembers }" :disabled="form.is_solo" @click="limitMembers = false">제한 없음</button>
                  <button type="button" class="chip" :class="{ active: limitMembers }" :disabled="form.is_solo" @click="limitMembers = true">인원 정하기</button>
                </div>
                <div class="input-group">
                  <input id="ch-max-members" v-model.number="form.max_members" type="number" min="2" :max="MAX_MEMBERS" class="form-control" :placeholder="limitMembers && !form.is_solo ? '10' : '제한 없음'" required data-label="정원" aria-label="정원" :disabled="form.is_solo || !limitMembers" data-test="max-members" />
                  <span class="input-group-text">명</span>
                </div>
              </div>
              <div class="col-sm-6">
                <div class="form-label">모집</div>
                <div class="form-check form-switch">
                  <input id="recruit" type="checkbox" class="form-check-input" :checked="!form.is_solo && form.is_recruiting" :disabled="form.is_solo"
                         @change="form.is_recruiting = $event.target.checked" />
                  <label for="recruit" class="form-check-label">멤버 모집 중</label>
                </div>
              </div>
            </div>
            <div v-if="goingPublic" class="alert alert-warning small py-2 mt-3 mb-0" data-test="public-notice">
              <i class="bi bi-exclamation-triangle me-1"></i>함께하기로 바꾸면 <strong>지금까지 쓴 게시판 글{{ soloPostCount ? ` ${soloPostCount}개가` : '이' }} 다른 사람에게 공개돼요.</strong>
              공개하고 싶지 않은 글은 먼저 지우거나 고쳐 주세요.
            </div>
          </div></div>

          <FormAlert :message="error" />
          <div class="d-flex gap-2">
            <button type="submit" class="btn btn-moi px-4" :disabled="!ready || submitting || categoryError">{{ isEdit ? '수정하기' : '챌린지 만들기' }}</button>
            <button type="button" class="btn btn-outline-secondary" @click="router.back()">취소</button>
          </div>
        </form>

      </div>
    </div>
  </div>
</template>

<style scoped>
.members.off { opacity: .5; }
.section-title { display: flex; align-items: center; gap: 0.5rem; font-weight: 700; color: var(--moi-navy); margin-bottom: 1rem; }
.section-title span {
  width: 24px; height: 24px; border-radius: 50%; background: var(--moi-primary); color: #fff;
  display: inline-flex; align-items: center; justify-content: center; font-size: 0.78rem;
}
</style>
