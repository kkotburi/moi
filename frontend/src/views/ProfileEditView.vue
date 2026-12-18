<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { changePassword } from '@/api/accounts'
import { errorMessage } from '@/utils/error'
import PageHeader from '@/components/PageHeader.vue'

const auth = useAuthStore()
const router = useRouter()

const profile = reactive({
  nickname: auth.user?.nickname || '',
  email: auth.user?.email || '',
  bio: auth.user?.bio || '',
  household_size: auth.user?.household_size || 1,
})
const passwords = reactive({ old_password: '', new_password1: '', new_password2: '' })
const withdrawPassword = ref('')
const message = ref({ profile: '', password: '', withdraw: '' })
const busy = ref('') // 보내는 중인 양식 ('profile' | 'password' | 'withdraw'), 중복 제출 방지

// 양식 하나를 보내는 동안 같은 양식을 다시 보내지 않게
async function send(key, request) {
  if (busy.value) return
  busy.value = key
  message.value[key] = ''
  try {
    await request()
  } catch (e) {
    message.value[key] = errorMessage(e)
  } finally {
    busy.value = ''
  }
}

const saveProfile = () => send('profile', async () => {
  await auth.updateProfile(profile)
  message.value.profile = '저장했어요.'
})

const savePassword = () => send('password', async () => {
  await changePassword(passwords)
  message.value.password = '비밀번호를 바꿨어요.'
  Object.assign(passwords, { old_password: '', new_password1: '', new_password2: '' })
})

async function onWithdraw() {
  const notice = [
    '탈퇴하면 가계부·글·댓글이 모두 지워지고 되돌릴 수 없어요.',
    '내가 만든 챌린지는 가장 먼저 들어온 멤버에게 방장이 넘어가요. (멤버가 없으면 삭제)',
    '탈퇴할까요?',
  ].join('\n')
  if (busy.value || !confirm(notice)) return
  await send('withdraw', async () => {
    await auth.withdraw(withdrawPassword.value)
    alert('탈퇴했어요. 그동안 이용해 주셔서 감사합니다.')
    router.push('/')
  })
}
</script>

<template>
  <div class="row justify-content-center">
    <div class="col-md-7">
      <PageHeader title="설정" icon="bi-gear" subtitle="프로필, 비밀번호, 회원 탈퇴를 관리해요" />

      <div class="card mb-4"><div class="card-body">
        <h6 class="fw-bold mb-3">프로필 수정</h6>
        <form @submit.prevent="saveProfile">
          <div class="mb-3">
            <label class="form-label">닉네임</label>
            <input v-model="profile.nickname" class="form-control" maxlength="20" required />
          </div>
          <div class="mb-3">
            <label class="form-label">이메일</label>
            <input v-model="profile.email" type="email" class="form-control" />
          </div>
          <div class="mb-3">
            <label class="form-label">소개</label>
            <textarea v-model="profile.bio" class="form-control" rows="2" maxlength="200"></textarea>
          </div>
          <div class="mb-3">
            <label class="form-label">가구원 수 (또래 소비 비교에 사용)</label>
            <select v-model.number="profile.household_size" class="form-select">
              <option :value="1">1인</option><option :value="2">2인</option><option :value="3">3인 이상</option>
            </select>
          </div>
          <button type="submit" class="btn btn-moi" :disabled="!!busy">저장</button>
          <span class="small ms-2">{{ message.profile }}</span>
        </form>
      </div></div>

      <div class="card mb-4"><div class="card-body">
        <h6 class="fw-bold mb-3">비밀번호 변경</h6>
        <form @submit.prevent="savePassword">
          <input v-model="passwords.old_password" type="password" class="form-control mb-2" placeholder="현재 비밀번호" required />
          <input v-model="passwords.new_password1" type="password" class="form-control mb-2" placeholder="새 비밀번호" required />
          <input v-model="passwords.new_password2" type="password" class="form-control mb-3" placeholder="새 비밀번호 확인" required />
          <button type="submit" class="btn btn-outline-secondary" :disabled="!!busy">변경</button>
          <span class="small ms-2">{{ message.password }}</span>
        </form>
      </div></div>

      <div class="card border-danger"><div class="card-body">
        <h6 class="fw-bold text-danger mb-3">회원탈퇴</h6>
        <form class="d-flex gap-2" @submit.prevent="onWithdraw">
          <input v-model="withdrawPassword" type="password" class="form-control" placeholder="비밀번호 확인" required />
          <button type="submit" class="btn btn-outline-danger text-nowrap" :disabled="!!busy">탈퇴</button>
        </form>
        <p class="small text-danger mt-2 mb-0">{{ message.withdraw }}</p>
      </div></div>
    </div>
  </div>
</template>
