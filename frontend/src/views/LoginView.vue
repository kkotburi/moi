<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { errorMessage } from '@/utils/error'
import { formProblem } from '@/utils/formCheck'
import FormAlert from '@/components/FormAlert.vue'
import { nextPath } from '@/utils/nextPath'
import { savePendingQuiz } from '@/utils/pendingQuiz'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const form = reactive({ username: '', password: '' })
const error = ref('')
const submitting = ref(false) // 로그인은 분당 횟수 제한이 있어 중복 제출을 막음

async function submit(event) {
  if (submitting.value) return
  error.value = formProblem(event.target)
  if (error.value) return
  submitting.value = true
  try {
    await auth.login(form)
    // 간이 검사 결과 화면의 '로그인하고 저장하기'로 왔을 때만 그 결과를 저장
    if (route.query.quiz === 'save') await savePendingQuiz(auth)
    router.push(nextPath(route.query.next) || '/')
  } catch (e) {
    // 400 은 아이디·비밀번호가 틀린 것 (서버 문구 '주어진 자격 증명으로…' 대신 쉬운 말로)
    error.value = e.response?.status === 400 ? '아이디나 비밀번호가 맞지 않아요.' : errorMessage(e, '로그인하지 못했어요.')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="row justify-content-center">
    <div class="col-md-6 col-lg-4">
      <div class="card mt-lg-4"><div class="card-body p-4 p-lg-5">
                <div class="text-center mb-4">
          <img class="auth-logo" src="@/assets/logo/moi_logo.svg" alt="모이" width="178" height="64" />
          <h4 class="fw-bold mt-3 mb-1">다시 만나서 반가워요</h4>
          <p class="small text-secondary mb-0">모이에 로그인하고 내 소비 리포트를 확인하세요</p>
        </div>
        <div v-if="route.query.idle" class="alert alert-info small py-2" role="status" data-test="idle-note">30분 동안 쓰지 않아 로그아웃했어요. 다시 로그인하면 보던 화면으로 돌아가요.</div>
        <form novalidate @submit.prevent="submit">
          <div class="mb-3">
            <label class="form-label" for="login-username">아이디</label>
            <input id="login-username" v-model="form.username" class="form-control" required data-label="아이디" autocomplete="username" />
          </div>
          <div class="mb-3">
            <label class="form-label" for="login-password">비밀번호</label>
            <input id="login-password" v-model="form.password" type="password" class="form-control" required data-label="비밀번호" autocomplete="current-password" />
          </div>
          <FormAlert :message="error" />
          <button type="submit" class="btn btn-moi w-100 py-2" :disabled="submitting">로그인</button>
        </form>
        <p v-if="route.query.quiz === 'save'" class="small text-secondary text-center mt-3 mb-0" data-test="quiz-save-note">
          로그인하면 방금 본 간이 검사 결과가 내 소비 MBTI로 저장돼요.
        </p>
        <p class="small text-center mt-3 mb-0">처음이신가요? <RouterLink :to="{ name: 'signup', query: nextPath(route.query.next) ? { next: route.query.next } : {} }" data-test="to-signup">회원가입</RouterLink></p>
      </div></div>
    </div>
  </div>
</template>
