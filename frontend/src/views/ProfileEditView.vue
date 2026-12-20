<script setup>
import { reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { changePassword, checkPassword as verifyPassword, deleteAvatar, uploadAvatar } from '@/api/accounts'
import { errorMessage } from '@/utils/error'
import { nextPath } from '@/utils/nextPath'
import PageHeader from '@/components/PageHeader.vue'
import UserAvatar from '@/components/UserAvatar.vue'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
// 다른 화면(예: 소비 분석)에서 왔으면 저장 뒤 그 화면으로 돌아감. 앱 안 주소만 허용
const next = nextPath(route.query.next)
const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

const profile = reactive({
  nickname: auth.user?.nickname || '',
  email: auth.user?.email || '',
  bio: auth.user?.bio || '',
  household_size: auth.user?.household_size || 1,
})
const passwords = reactive({ old_password: '', new_password1: '', new_password2: '' })
const withdrawPassword = ref('')
const withdrawReady = ref(false) // 비밀번호가 맞는 것을 확인해야 탈퇴 버튼이 켜짐 (12/19 유저테스트 프로필 9)
const message = ref({ avatar: '', profile: '', password: '', withdraw: '' })
const failed = ref({ avatar: false, profile: false, password: false, withdraw: false }) // 알림을 빨간색(오류)으로 보일지
const busy = ref('') // 보내는 중인 양식 ('avatar' | 'profile' | 'password' | 'withdraw'), 중복 제출 방지

// 프로필 사진 (12/19 회의 프로필 6): 고르면 바로 올림. 서버도 형식·크기를 다시 확인함
const AVATAR_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const AVATAR_MAX_MB = 5
const avatarInput = ref(null)

function pickAvatar(event) {
  const file = event.target.files?.[0]
  event.target.value = '' // 같은 파일을 다시 골라도 동작하게
  if (!file) return
  if (!AVATAR_TYPES.includes(file.type)) return warn('avatar', 'JPG, PNG, WEBP 사진만 올릴 수 있어요.')
  if (file.size > AVATAR_MAX_MB * 1024 * 1024) return warn('avatar', `사진은 ${AVATAR_MAX_MB}MB까지 올릴 수 있어요.`)
  return send('avatar', async () => {
    const { data } = await uploadAvatar(file)
    auth.user = { ...auth.user, avatar: data.avatar }
    message.value.avatar = '프로필 사진을 바꿨어요.'
  })
}

const removeAvatar = () => send('avatar', async () => {
  await deleteAvatar()
  auth.user = { ...auth.user, avatar: '' }
  message.value.avatar = '프로필 사진을 지웠어요.'
})

// 양식 하나를 보내는 동안 같은 양식을 다시 보내지 않게
async function send(key, request) {
  if (busy.value) return
  busy.value = key
  message.value[key] = ''
  failed.value[key] = false
  try {
    await request()
  } catch (e) {
    warn(key, errorMessage(e))
  } finally {
    busy.value = ''
  }
}

// 브라우저 기본 말풍선 대신 양식 아래 알림으로 보여 줌 (form 에 novalidate)
function warn(key, text) {
  message.value[key] = text
  failed.value[key] = true
}

function checkProfile() {
  if (!profile.nickname.trim()) return '닉네임을 입력해 주세요.'
  if (profile.email && !EMAIL_RE.test(profile.email)) return '이메일 형식을 확인해 주세요. (예: moi@example.com)'
  return ''
}

function checkPassword() {
  const { old_password: old, new_password1: p1, new_password2: p2 } = passwords
  if (!old || !p1 || !p2) return '현재 비밀번호와 새 비밀번호를 모두 입력해 주세요.'
  if (p1 !== p2) return '새 비밀번호와 확인이 달라요.'
  if (p1 === old) return '현재 비밀번호와 다른 비밀번호를 입력해 주세요.'
  return ''
}

function saveProfile() {
  const problem = checkProfile()
  if (problem) return warn('profile', problem)
  return send('profile', async () => {
    await auth.updateProfile(profile)
    if (next) return router.push(next)
    message.value.profile = '저장했어요.'
  })
}

function savePassword() {
  const problem = checkPassword()
  if (problem) return warn('password', problem)
  return doSavePassword()
}

const doSavePassword = () => send('password', async () => {
  await changePassword(passwords)
  message.value.password = '비밀번호를 바꿨어요.'
  Object.assign(passwords, { old_password: '', new_password1: '', new_password2: '' })
})

watch(withdrawPassword, () => {
  withdrawReady.value = false
  message.value.withdraw = ''
})

function confirmPassword() {
  if (!withdrawPassword.value) return warn('withdraw', '비밀번호를 입력해 주세요.')
  const typed = withdrawPassword.value
  return send('withdraw', async () => {
    await verifyPassword(typed)
    if (withdrawPassword.value === typed) withdrawReady.value = true // 확인하는 사이 고쳤으면 다시 확인
  })
}

async function onWithdraw() {
  const notice = [
    '탈퇴하면 가계부·글·댓글이 모두 지워지고 되돌릴 수 없어요.',
    '내가 만든 챌린지는 가장 먼저 들어온 멤버에게 방장이 넘어가요. (멤버가 없으면 삭제)',
    '탈퇴할까요?',
  ].join('\n')
  if (!withdrawReady.value || busy.value || !confirm(notice)) return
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
        <h6 class="fw-bold mb-3">프로필 사진</h6>
        <div class="d-flex flex-wrap align-items-center gap-3">
          <UserAvatar v-if="auth.user" :user="auth.user" :size="72" />
          <div class="d-flex flex-wrap gap-2">
            <input ref="avatarInput" type="file" class="d-none" :accept="AVATAR_TYPES.join(',')" data-test="avatar-input" @change="pickAvatar" />
            <button type="button" class="btn btn-outline-secondary" :disabled="!!busy" data-test="avatar-pick" @click="avatarInput.click()">
              {{ busy === 'avatar' ? '올리는 중...' : (auth.user?.avatar ? '사진 바꾸기' : '사진 올리기') }}
            </button>
            <button v-if="auth.user?.avatar" type="button" class="btn btn-link text-secondary" :disabled="!!busy" data-test="avatar-remove" @click="removeAvatar">
              사진 지우기
            </button>
          </div>
        </div>
        <p class="small text-secondary mt-2 mb-0">JPG·PNG·WEBP, {{ AVATAR_MAX_MB }}MB까지. 가운데를 정사각형으로 잘라 저장하고, 사진 속 위치 정보는 지워요.</p>
        <p v-if="message.avatar" class="small mt-2 mb-0" :class="failed.avatar ? 'text-danger' : 'text-success'" data-test="avatar-message">{{ message.avatar }}</p>
      </div></div>

      <div class="card mb-4"><div class="card-body">
        <h6 class="fw-bold mb-3">프로필 수정</h6>
        <form novalidate @submit.prevent="saveProfile">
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
          <div v-if="message.profile" class="alert small py-2" :class="failed.profile ? 'alert-danger' : 'alert-success'" role="alert" data-test="profile-msg">{{ message.profile }}</div>
          <button type="submit" class="btn btn-moi" :disabled="!!busy">{{ next ? '저장하고 돌아가기' : '저장' }}</button>
        </form>
      </div></div>

      <div class="card mb-4"><div class="card-body">
        <h6 class="fw-bold mb-3">비밀번호 변경</h6>
        <form novalidate @submit.prevent="savePassword">
          <input v-model="passwords.old_password" type="password" class="form-control mb-2" placeholder="현재 비밀번호" required />
          <input v-model="passwords.new_password1" type="password" class="form-control mb-2" placeholder="새 비밀번호" required />
          <input v-model="passwords.new_password2" type="password" class="form-control mb-3" placeholder="새 비밀번호 확인" required />
          <div v-if="message.password" class="alert small py-2" :class="failed.password ? 'alert-danger' : 'alert-success'" role="alert" data-test="password-msg">{{ message.password }}</div>
          <button type="submit" class="btn btn-outline-secondary" :disabled="!!busy">변경</button>
        </form>
      </div></div>

      <div class="card border-danger"><div class="card-body">
        <h6 class="fw-bold text-danger mb-3">회원탈퇴</h6>
        <p class="small text-secondary mb-2">비밀번호를 확인하면 탈퇴 버튼을 누를 수 있어요.</p>
        <form class="d-flex gap-2" novalidate @submit.prevent="confirmPassword">
          <input v-model="withdrawPassword" type="password" class="form-control" placeholder="현재 비밀번호" autocomplete="current-password" data-test="withdraw-password" />
          <button type="submit" class="btn btn-outline-secondary text-nowrap" :disabled="!!busy || withdrawReady" data-test="withdraw-check">{{ withdrawReady ? '확인됨' : '확인' }}</button>
          <button type="button" class="btn btn-outline-danger text-nowrap" :disabled="!!busy || !withdrawReady" data-test="withdraw" @click="onWithdraw">탈퇴</button>
        </form>
        <div v-if="message.withdraw" class="alert alert-danger small py-2 mt-2 mb-0" role="alert">{{ message.withdraw }}</div>
      </div></div>
    </div>
  </div>
</template>
