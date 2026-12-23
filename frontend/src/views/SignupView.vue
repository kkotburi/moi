<script setup>
import { reactive, ref } from 'vue'
import { nextPath } from '@/utils/nextPath'
import { savePendingQuiz } from '@/utils/pendingQuiz'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { checkAvailability } from '@/api/accounts'
import { formProblems } from '@/utils/formCheck'
import { USERNAME_MESSAGE, USERNAME_RULE } from '@/utils/limits'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const form = reactive({ username: '', nickname: '', email: '', household_size: 1, password1: '', password2: '' })
const errors = ref({})
const submitting = ref(false)

// 아이디·닉네임 중복을 칸을 벗어날 때 미리 확인 (12/19 회의 유저 5). 확인한 값과 지금 값이 같을 때만 결과를 보여 줌
const CHECKED = ['username', 'nickname']
const checks = reactive({ username: null, nickname: null }) // { value, available, message }
const checkFor = (key) => (checks[key] && checks[key].value === form[key].trim() ? checks[key] : null)

async function check(key) {
  const value = form[key].trim()
  if (!value || checkFor(key)) return
  try {
    const { data } = await checkAvailability({ [key]: value })
    if (form[key].trim() === value) checks[key] = { value, ...data[key] }
  } catch {
    // 확인을 못 해도 가입할 때 서버가 다시 검사하므로 막지 않음
  }
}

function onInput(key) {
  if (errors.value[key]) errors.value = { ...errors.value, [key]: undefined } // 고치기 시작하면 서버 오류 지움
  const value = form[key].trim()
  // 한글처럼 못 쓰는 글자는 칸을 벗어나기 전에 바로 알림 (서버에 물어보지 않음)
  if (key === 'username' && value && !USERNAME_RULE.test(value)) checks.username = { value, available: false, message: USERNAME_MESSAGE }
}

async function submit(event) {
  if (submitting.value) return
  const problems = formProblems(event.target)
  if (problems.length) {
    errors.value = Object.fromEntries(problems.map((p) => [p.name, [p.message]]))
    return
  }
  await Promise.all(CHECKED.map(check))
  const taken = CHECKED.filter((key) => checkFor(key)?.available === false)
  if (taken.length) {
    errors.value = Object.fromEntries(taken.map((key) => [key, [checkFor(key).message]]))
    return
  }
  submitting.value = true
  errors.value = {}
  try {
    await auth.signup(form)
    // 보던 화면이 있으면 그리로 돌아감. 없으면 가입 전에 해 본 간이 검사 결과를 저장하고 홈으로, 검사도 안 했으면 간이 검사로
    const saved = await savePendingQuiz(auth)
    router.push(nextPath(route.query.next) || (saved ? '/' : '/mbti/quiz'))
  } catch (e) {
    errors.value = e.response?.data || { non_field_errors: ['회원가입에 실패했어요.'] }
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="row justify-content-center">
    <div class="col-md-6 col-lg-5">
      <div class="card mt-lg-4"><div class="card-body p-4 p-lg-5">
                <div class="text-center mb-4">
          <img class="auth-logo" src="@/assets/logo/moi_logo.svg" alt="모이" width="178" height="64" />
          <h4 class="fw-bold mt-3 mb-1">모이 시작하기</h4>
          <p class="small text-secondary mb-0">1분이면 가입하고 바로 가계부를 쓸 수 있어요</p>
        </div>
        <form novalidate @submit.prevent="submit">
          <div v-for="field in [
            { key: 'username', label: '아이디', type: 'text', hint: '영문과 숫자로 만들어 주세요. 한글은 쓸 수 없어요.' },
            { key: 'nickname', label: '닉네임', type: 'text' },
            { key: 'email', label: '이메일 (선택)', type: 'email' },
            { key: 'password1', label: '비밀번호', type: 'password' },
            { key: 'password2', label: '비밀번호 확인', type: 'password' },
          ]" :key="field.key" class="mb-3">
            <label class="form-label" :for="`signup-${field.key}`">{{ field.label }}</label>
            <input :id="`signup-${field.key}`" v-model="form[field.key]" :type="field.type" :name="field.key" class="form-control" :data-test="field.key"
                   :data-label="field.label"
                   :class="{
                     'is-invalid': errors[field.key] || checkFor(field.key)?.available === false,
                     'is-valid': !errors[field.key] && checkFor(field.key)?.available,
                   }"
                   :required="field.key !== 'email'"
                   @input="onInput(field.key)" @blur="CHECKED.includes(field.key) && check(field.key)" />
            <div v-for="msg in errors[field.key]" :key="msg" class="invalid-feedback">{{ msg }}</div>
            <div v-if="!errors[field.key] && checkFor(field.key)" :data-test="`${field.key}-check`"
                 :class="checkFor(field.key).available ? 'valid-feedback' : 'invalid-feedback'">{{ checkFor(field.key).message }}</div>
            <div v-if="field.hint && !errors[field.key] && !checkFor(field.key)" class="form-text">{{ field.hint }}</div>
          </div>
          <div class="mb-3">
            <label class="form-label" for="signup-household">가구원 수 (같은 인원 가구와 비교할 때 사용)</label>
            <select id="signup-household" v-model.number="form.household_size" class="form-select">
              <option :value="1">1인</option><option :value="2">2인</option><option :value="3">3인 이상</option>
            </select>
          </div>
          <p v-for="msg in errors.non_field_errors" :key="msg" class="text-danger small">{{ msg }}</p>
          <button type="submit" class="btn btn-moi w-100 py-2" :disabled="submitting">가입하기</button>
        </form>
      </div></div>
    </div>
  </div>
</template>
