<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { createChallenge, fetchChallenge, updateChallenge } from '@/api/challenges'
import { fetchCategories } from '@/api/ledger'
import { addDays, daysBetween, today, won } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import PageHeader from '@/components/PageHeader.vue'
import { MAX_AMOUNT, MAX_CHALLENGE_DAYS, MAX_MEMBERS } from '@/utils/limits'

const route = useRoute()
const router = useRouter()
const isEdit = !!route.params.id
const categories = ref([])
const error = ref('')
const submitting = ref(false)
// 수정할 챌린지를 다 불러오기 전에는 저장 버튼을 막음 (기본값으로 덮어쓰지 않게)
const ready = ref(!isEdit)
const loadError = ref('')

// 양식: 제목, 카테고리, 무엇을, 얼마동안, 얼마나, 모임 설정
const form = reactive({
  title: '', category: null, what: '', description: '',
  start_on: today(), days: 14,
  target_amount: null, target_text: '',
  max_members: null, is_recruiting: true, is_solo: false,
})
const endOn = computed(() => addDays(form.start_on, Math.max(1, Number(form.days) || 1) - 1))

async function loadChallenge() {
  loadError.value = ''
  try {
    const { data } = await fetchChallenge(route.params.id)
    Object.assign(form, {
      title: data.title, category: data.category, what: data.what, description: data.description,
      start_on: data.start_on, days: daysBetween(data.start_on, data.end_on),
      target_amount: data.target_amount, target_text: data.target_text,
      max_members: data.max_members, is_recruiting: data.is_recruiting, is_solo: data.is_solo,
    })
    ready.value = true
  } catch (e) {
    loadError.value = errorMessage(e, '수정할 챌린지를 불러오지 못했어요.')
  }
}

onMounted(async () => {
  if (isEdit) loadChallenge()
  try {
    categories.value = (await fetchCategories()).data
  } catch { /* 카테고리 목록만 비워 둠 ('전체'로 만들 수 있음) */ }
})

async function submit() {
  if (!ready.value || submitting.value) return
  const { days, ...rest } = form
  const body = {
    ...rest,
    end_on: endOn.value,
    target_amount: rest.target_amount || null,
    // 혼자 하기는 서버가 모집 안 함·정원 1명으로 저장함. 혼자 → 함께로 바꿀 때 정원 1명이 남지 않게 비움
    max_members: rest.is_solo ? 1 : (rest.max_members > 1 ? rest.max_members : null),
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
    <div class="col-lg-9">
      <PageHeader :title="isEdit ? '챌린지 수정' : '챌린지 만들기'" icon="bi-flag"
                  subtitle="무엇을, 얼마동안, 얼마나 아낄지 정하고 함께할 사람을 모아요" />
      <div v-if="loadError" class="alert alert-warning d-flex justify-content-between align-items-center gap-2">
        <span>{{ loadError }}</span>
        <button type="button" class="btn btn-sm btn-outline-secondary" @click="loadChallenge">다시 시도</button>
      </div>
      <div class="row g-4">
        <form class="col-md-8" @submit.prevent="submit">
          <div class="card mb-3"><div class="card-body">
            <div class="section-title"><span>1</span>기본 정보</div>
            <label class="form-label">제목</label>
            <input v-model="form.title" class="form-control mb-3" maxlength="50" placeholder="예: 한 달 카페 3만 원으로 살기" required />
            <div class="row g-2">
              <div class="col-sm-5">
                <label class="form-label">카테고리</label>
                <select v-model="form.category" class="form-select">
                  <option :value="null">전체</option>
                  <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
                </select>
              </div>
              <div class="col-sm-7">
                <label class="form-label">무엇을</label>
                <input v-model="form.what" class="form-control" maxlength="100" placeholder="예: 카페 음료 구매" required />
              </div>
            </div>
            <label class="form-label mt-3">설명</label>
            <textarea v-model="form.description" class="form-control" rows="3" placeholder="인증 방법, 규칙 등을 적어 주세요"></textarea>
          </div></div>

          <div class="card mb-3"><div class="card-body">
            <div class="section-title"><span>2</span>얼마동안 · 얼마나</div>
            <div class="row g-2 mb-3">
              <div class="col-sm-6">
                <label class="form-label">시작일</label>
                <input v-model="form.start_on" type="date" class="form-control" required />
              </div>
              <div class="col-sm-6">
                <label class="form-label">기간</label>
                <div class="input-group">
                  <input v-model.number="form.days" type="number" min="1" :max="MAX_CHALLENGE_DAYS" class="form-control" required />
                  <span class="input-group-text">일</span>
                </div>
              </div>
            </div>
            <div class="chips mb-3">
              <button v-for="d in [7, 14, 30, 60]" :key="d" type="button" class="chip" :class="{ active: form.days === d }" @click="form.days = d">{{ d }}일</button>
            </div>
            <div class="row g-2">
              <div class="col-sm-5">
                <label class="form-label">목표 금액</label>
                <div class="input-group">
                  <input v-model.number="form.target_amount" type="number" min="0" :max="MAX_AMOUNT" step="1000" class="form-control" placeholder="30000" />
                  <span class="input-group-text">원</span>
                </div>
              </div>
              <div class="col-sm-7">
                <label class="form-label">목표 설명</label>
                <input v-model="form.target_text" class="form-control" maxlength="100" placeholder="예: 기간 동안 3만 원 이하로 쓰기" />
              </div>
            </div>
          </div></div>

          <div class="card mb-3"><div class="card-body">
            <div class="section-title"><span>3</span>모임 설정</div>
            <div class="form-check form-switch mb-3">
              <input id="solo" v-model="form.is_solo" type="checkbox" class="form-check-input" />
              <label for="solo" class="form-check-label">혼자 하기 <small class="text-secondary">(모집하지 않고, 글은 나만 보는 메모로 저장)</small></label>
            </div>
            <div v-if="!form.is_solo" class="row g-2 align-items-end">
              <div class="col-sm-6">
                <label class="form-label">정원 (비우면 제한 없음)</label>
                <div class="input-group">
                  <input v-model.number="form.max_members" type="number" min="1" :max="MAX_MEMBERS" class="form-control" />
                  <span class="input-group-text">명</span>
                </div>
              </div>
              <div class="col-sm-6">
                <div class="form-check form-switch mb-2">
                  <input id="recruit" v-model="form.is_recruiting" type="checkbox" class="form-check-input" />
                  <label for="recruit" class="form-check-label">멤버 모집 중</label>
                </div>
              </div>
            </div>
          </div></div>

          <p v-if="error" class="text-danger small">{{ error }}</p>
          <div class="d-flex gap-2">
            <button type="submit" class="btn btn-moi px-4" :disabled="!ready || submitting">{{ isEdit ? '수정하기' : '챌린지 만들기' }}</button>
            <button type="button" class="btn btn-outline-secondary" @click="router.back()">취소</button>
          </div>
        </form>

        <aside class="col-md-4">
          <div class="card preview sticky-md-top" style="top: 90px"><div class="card-body">
            <div class="small text-secondary mb-2">미리보기</div>
            <span class="badge text-bg-light mb-2">{{ categories.find((c) => c.id === form.category)?.name || '전체' }}</span>
            <h6 class="fw-bold">{{ form.title || '챌린지 제목' }}</h6>
            <p class="small text-secondary mb-3">{{ form.what || '무엇을 아낄지' }}</p>
            <ul class="list-unstyled small mb-0">
              <li class="py-1"><div class="text-secondary">기간 ({{ form.days || 0 }}일)</div><div class="text-nowrap">{{ form.start_on }} ~ {{ endOn }}</div></li>
              <li class="d-flex justify-content-between py-1"><span class="text-secondary">목표</span><strong class="text-moi">{{ form.target_amount ? won(form.target_amount) : '-' }}</strong></li>
              <li class="d-flex justify-content-between py-1"><span class="text-secondary">정원</span><span>{{ form.max_members ? `${form.max_members}명` : '제한 없음' }}</span></li>
            </ul>
          </div></div>
        </aside>
      </div>
    </div>
  </div>
</template>

<style scoped>
.section-title { display: flex; align-items: center; gap: 0.5rem; font-weight: 700; color: var(--moi-navy); margin-bottom: 1rem; }
.section-title span {
  width: 24px; height: 24px; border-radius: 50%; background: var(--moi-primary); color: #fff;
  display: inline-flex; align-items: center; justify-content: center; font-size: 0.78rem;
}
.preview { border-top: 4px solid var(--moi-primary); }
</style>
