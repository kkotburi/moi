<script setup>
import { computed, nextTick, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import {
  createChallengePost, deleteChallenge, fetchChallenge, fetchChallengePosts, fetchMembers,
  joinChallenge, leaveChallenge, likeChallenge, unlikeChallenge,
} from '@/api/challenges'
import UserLink from '@/components/UserLink.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import Pagination from '@/components/Pagination.vue'
import RelevanceBadge from '@/components/RelevanceBadge.vue'
import ChallengeCalendar from '@/components/ChallengeCalendar.vue'
import { periodProgress, relativeTime, won } from '@/utils/format'
import { ruleHow, ruleWhat } from '@/utils/rules'
import { errorMessage, loadErrorMessage } from '@/utils/error'
import { formProblem } from '@/utils/formCheck'
import LoadState from '@/components/LoadState.vue'
import FormAlert from '@/components/FormAlert.vue'
import PostImagePicker from '@/components/PostImagePicker.vue'
import { MAX_POST_LENGTH } from '@/utils/limits'
import { useLoader } from '@/composables/useLoader'
import { askConfirm, showAlert } from '@/utils/dialog'

const STATUS = {
  upcoming: { label: '시작 전', cls: 'text-bg-warning' },
  ongoing: { label: '진행 중', cls: 'badge-primary-soft' },
  ended: { label: '종료', cls: 'text-bg-secondary' },
}
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const id = route.params.id

const challenge = ref(null)
const members = ref([])
const posts = ref({ results: [], next: null, previous: null })
const postFilter = reactive({ relevance: '', page: 1 })
const newPost = reactive({ title: '', content: '', images: [] })
const posting = ref(false)
const notice = ref('')
const postError = ref('')
const acting = ref(false) // 참여·나가기·삭제 중복 클릭 방지
const liking = ref(false) // 좋아요는 따로 막음 (같이 막으면 누를 때마다 삭제 버튼이 깜빡임)
const { error: loadError, missing, run: runChallenge } = useLoader((e) => loadErrorMessage(e, '챌린지'))
// 글 필터·쪽을 빠르게 바꿔도 마지막 조건의 응답만 반영
const { error: postsError, run: runPosts } = useLoader('게시판 글을 불러오지 못했어요.')

async function loadChallenge() {
  const res = await runChallenge(() => Promise.all([fetchChallenge(id), fetchMembers(id)]))
  if (!res) return // 이미 보고 있던 내용은 그대로 두고 위에 알림만 보임
  const [c, m] = res
  challenge.value = c.data
  members.value = m.data
}

async function loadPosts() {
  const params = { page: postFilter.page }
  if (postFilter.relevance) params.relevance = postFilter.relevance
  const res = await runPosts(() => fetchChallengePosts(id, params))
  if (res) posts.value = res.data
}

// 처음부터 못 불러왔으면 게시판 글도 함께 다시 불러옴
const retry = () => Promise.all([loadChallenge(), loadPosts()])

function needLogin() {
  if (auth.isLoggedIn) return false
  router.push({ name: 'login', query: { next: route.fullPath } })
  return true
}

async function act(fn, lock = acting) {
  if (needLogin() || lock.value) return
  lock.value = true
  try {
    await fn(id)
    await loadChallenge()
  } catch (e) {
    showAlert(errorMessage(e))
  } finally {
    lock.value = false
  }
}

// 템플릿에서는 ref 가 값으로 풀려서 잠금(liking)을 넘길 수 없어 여기서 넘김
const toggleLike = () => act(challenge.value.is_liked ? unlikeChallenge : likeChallenge, liking)

async function leave() {
  const msg = '모임을 나가면 새 기록과 글을 쓸 수 없어요. 지금까지의 기록과 글은 남고, 다시 참여할 수 있어요. 나갈까요?'
  if (await askConfirm(msg, { okText: '나가기', danger: true })) act(leaveChallenge)
}

async function remove() {
  if (acting.value || !(await askConfirm('챌린지를 삭제하면 게시판 글과 댓글도 모두 지워져요. 삭제할까요?', { okText: '삭제', danger: true }))) return
  acting.value = true
  try {
    await deleteChallenge(id)
    router.push({ name: 'challenges' })
  } catch (e) {
    showAlert(errorMessage(e, '삭제하지 못했어요.'))
  } finally {
    acting.value = false
  }
}

async function submitPost(event) {
  if (posting.value) return
  notice.value = ''
  postError.value = formProblem(event.target)
  if (postError.value) return
  posting.value = true
  try {
    // 혼자 하기도 같은 게시판에 씀 (12/19 회의). 혼자 하는 동안에는 서버가 만든 사람에게만 보여 줌
    const { data } = await createChallengePost(id, { ...newPost })
    Object.assign(newPost, { title: '', content: '', images: [] })
    notice.value = data.is_private
      ? '비공개 메모로 저장했어요. 나만 볼 수 있어요.'
      : `AI 판단: ${data.relevance_display}${data.relevance_reason ? ` - ${data.relevance_reason}` : ''}`
    postFilter.page = 1
    await Promise.all([loadPosts(), loadChallenge()])
  } catch (e) {
    postError.value = errorMessage(e)
  } finally {
    posting.value = false
  }
}

const progress = computed(() => (challenge.value ? periodProgress(challenge.value.start_on, challenge.value.end_on) : 0))
const isCreator = computed(() => auth.user?.id === challenge.value?.creator.id)
// 규칙이나 목표가 있는 챌린지에 '성공 캘린더' 탭이 있음 (?tab=feed | calendar)
// 주소에 탭이 없으면 참여 중인 사람은 매일 기록하는 캘린더부터
const tab = computed(() => {
  const c = challenge.value
  if (!c?.has_calendar) return 'feed'
  if (route.query.tab) return route.query.tab === 'calendar' ? 'calendar' : 'feed'
  return c.is_member ? 'calendar' : 'feed'
})
function setTab(name) {
  router.replace({ query: { ...route.query, tab: name } })
}
// 끝난 챌린지의 '내 결과 보기': 캘린더 탭을 열고 그 자리로 내려감
const tabsEl = ref(null)
async function showResult() {
  setTab('calendar')
  await nextTick()
  tabsEl.value?.scrollIntoView({ behavior: 'smooth', block: 'start' })
}
const isFull = computed(() => challenge.value?.max_members && challenge.value.member_count >= challenge.value.max_members)

// 정원은 챌린지 수정 화면에서만 바꿈 (상세의 '정원 바로 수정'은 12/19 회의로 뺌)
const seatsLeft = computed(() => (challenge.value?.max_members ? challenge.value.max_members - members.value.length : null))

onMounted(loadChallenge)
watch(() => postFilter.relevance, () => { postFilter.page = 1 })
watch(() => ({ ...postFilter }), loadPosts, { immediate: true, deep: true })
</script>

<template>
  <RouterLink to="/challenges" class="back-link"><i class="bi bi-arrow-left"></i>챌린지 목록</RouterLink>
  <div v-if="loadError && !missing && challenge" class="alert alert-warning d-flex justify-content-between align-items-center gap-2" role="alert">
    <span>{{ loadError }}</span>
    <button type="button" class="btn btn-sm btn-outline-secondary text-nowrap" @click="loadChallenge">다시 시도</button>
  </div>
  <p v-if="missing" class="text-secondary">{{ loadError }}</p>
  <LoadState v-else-if="loadError && !challenge" :error="loadError" @retry="retry" />
  <div v-else-if="challenge" class="layout">
    <div class="area-summary">
      <!-- 요약 -->
      <div class="card summary"><div class="card-body p-4">
        <div class="d-flex flex-wrap gap-2 mb-3">
          <span class="badge text-bg-light"><i class="bi bi-tag me-1"></i>{{ challenge.category_name }}</span>
          <span class="badge" :class="STATUS[challenge.status].cls">{{ STATUS[challenge.status].label }}</span>
          <span v-if="challenge.is_solo" class="badge text-bg-info"><i class="bi bi-person me-1"></i>혼자 하기</span>
          <span v-else-if="!challenge.is_recruiting || isFull" class="badge text-bg-danger">모집 마감</span>
          <span v-if="challenge.is_member" class="badge text-bg-success"><i class="bi bi-check2 me-1"></i>참여 중</span>
        </div>
        <h3 class="fw-bold mb-2">{{ challenge.title }}</h3>
        <div class="d-flex align-items-center gap-2 small text-secondary mb-4">
          <UserAvatar :user="challenge.creator" :size="24" />
          <UserLink :user="challenge.creator" class="text-reset fw-semibold" />
          <span>· {{ relativeTime(challenge.created_at) }} 개설</span>
        </div>

        <div class="row g-2 mb-4">
          <div class="col-6 col-md-3"><div class="info">
            <i class="bi bi-bullseye"></i><span class="label">무엇을</span><strong>{{ ruleWhat(challenge) }}</strong>
          </div></div>
          <div class="col-6 col-md-3"><div class="info">
            <i class="bi bi-cash-coin"></i><span class="label">얼마나</span>
            <strong class="text-moi">{{ ruleHow(challenge) || (challenge.target_amount ? won(challenge.target_amount) : (challenge.target_text || '-')) }}</strong>
          </div></div>
          <div class="col-6 col-md-3"><div class="info">
            <i class="bi bi-calendar3"></i><span class="label">얼마동안</span><strong>{{ challenge.duration_days }}일</strong>
          </div></div>
          <div class="col-6 col-md-3"><div class="info">
            <i class="bi bi-people"></i><span class="label">모임</span>
            <strong v-if="challenge.is_solo">혼자</strong>
            <strong v-else>{{ challenge.member_count }}명<template v-if="challenge.max_members"> / {{ challenge.max_members }}</template></strong>
          </div></div>
        </div>

        <div class="d-flex justify-content-between small text-secondary mb-1">
          <span>{{ challenge.start_on }} ~ {{ challenge.end_on }}</span>
          <span>기간 {{ Math.round(progress * 100) }}% 지남</span>
        </div>
        <div class="progress mb-4" style="height: 8px"><div class="progress-bar" :style="{ width: `${progress * 100}%` }"></div></div>

        <p v-if="challenge.target_amount && challenge.target_text" class="small text-secondary mb-2">{{ challenge.target_text }}</p>
        <p v-if="challenge.description" class="pre-wrap mb-4">{{ challenge.description }}</p>

        <!-- 끝난 챌린지: 결과 확인과 다음 챌린지로 -->
        <div v-if="challenge.status === 'ended' && challenge.is_member" class="ended-box mb-4" data-test="ended-box">
          <div class="fw-semibold mb-1"><i class="bi bi-flag-fill me-1"></i>챌린지가 끝났어요. 수고했어요!</div>
          <div class="d-flex flex-wrap gap-2 mt-2">
            <button v-if="challenge.has_calendar" type="button" class="btn btn-sm btn-outline-success" @click="showResult">내 결과 보기</button>
            <RouterLink to="/challenges/recommend" class="btn btn-sm btn-moi">다음 챌린지 추천 받기 <i class="bi bi-arrow-right"></i></RouterLink>
          </div>
        </div>

        <div class="d-flex flex-wrap gap-2 align-items-center">
          <button v-if="!challenge.is_member && !challenge.is_solo" type="button" class="btn btn-moi px-4" :disabled="acting || !challenge.is_recruiting || isFull || challenge.status === 'ended'"
                  @click="act(joinChallenge)"><i class="bi bi-person-plus me-1"></i>모임 참여하기</button>
          <button type="button" class="like-btn" :class="{ on: challenge.is_liked }" :disabled="liking" :aria-label="`좋아요 ${challenge.like_count}`" :aria-pressed="challenge.is_liked" @click="toggleLike">
            <i class="bi" :class="challenge.is_liked ? 'bi-heart-fill' : 'bi-heart'"></i>{{ challenge.like_count }}
          </button>
          <template v-if="isCreator">
            <RouterLink :to="{ name: 'challenge-edit', params: { id } }" class="btn btn-sm btn-outline-secondary ms-auto"><i class="bi bi-pencil me-1"></i>수정</RouterLink>
            <button type="button" class="btn btn-sm btn-outline-danger" :disabled="acting" @click="remove"><i class="bi bi-trash3 me-1"></i>삭제</button>
          </template>
          <!-- 나가기는 자주 쓰지 않으므로 작게, 오른쪽 끝에 (누르면 한 번 더 확인) -->
          <button v-else-if="challenge.is_member" type="button" class="btn btn-sm btn-link text-secondary ms-auto" :disabled="acting" data-test="leave" @click="leave">모임 나가기</button>
        </div>
      </div></div>

    </div>

    <div class="area-main">
      <ul v-if="challenge.has_calendar" ref="tabsEl" class="nav nav-pills mb-3 tabs-anchor">
        <li class="nav-item"><button type="button" class="nav-link" :class="{ active: tab === 'feed' }" @click="setTab('feed')">게시판</button></li>
        <li class="nav-item"><button type="button" class="nav-link" :class="{ active: tab === 'calendar' }" data-test="tab-calendar" @click="setTab('calendar')">성공 캘린더</button></li>
      </ul>

      <template v-if="tab === 'calendar'">
        <ChallengeCalendar v-if="challenge.is_member" :challenge-id="id" :start-on="challenge.start_on" :end-on="challenge.end_on" />
        <div v-else class="card"><div class="card-body small text-secondary">
          <i class="bi bi-lock me-1"></i>모임에 참여하면 매일 기록하고 성공 캘린더를 볼 수 있어요.
        </div></div>
      </template>

      <template v-else>
      <!-- 게시판 -->
      <h5 class="fw-bold mb-3">게시판</h5>

      <div v-if="challenge.is_member" class="card mb-3 composer"><div class="card-body">
        <form novalidate @submit.prevent="submitPost">
          <input v-model="newPost.title" class="form-control mb-2 fw-semibold" maxlength="100" placeholder="제목 (예: 3일차 인증)" required data-label="제목" />
          <textarea v-model="newPost.content" class="form-control mb-1" rows="3" :maxlength="MAX_POST_LENGTH" placeholder="오늘의 인증, 후기, 절약 팁을 남겨 주세요" required data-label="내용"></textarea>
          <div class="small text-secondary text-end mb-2" data-test="post-length">{{ newPost.content.length.toLocaleString() }} / {{ MAX_POST_LENGTH.toLocaleString() }}자</div>
          <PostImagePicker v-model="newPost.images" :disabled="posting" class="mb-3" />
          <div class="d-flex flex-wrap align-items-center gap-2">
            <span v-if="challenge.is_solo" class="small text-secondary" data-test="solo-board-note"><i class="bi bi-lock me-1"></i>혼자 하는 동안에는 나만 볼 수 있어요. 함께하기로 바꾸면 공개돼요.</span>
            <span v-else class="small text-secondary"><i class="bi bi-robot me-1"></i>AI가 챌린지와 얼마나 관련 있는 글인지 배지로 표시해요.</span>
            <button type="submit" class="btn btn-moi ms-auto" :disabled="posting">
              <span v-if="posting" class="spinner-border spinner-border-sm me-1"></span>{{ posting ? '저장 중' : '글 올리기' }}
            </button>
          </div>
          <FormAlert class="mt-3 mb-0" :message="postError" />
          <p v-if="notice" class="small notice mt-3 mb-0">{{ notice }}</p>
        </form>
      </div></div>
      <div v-else class="card mb-3"><div class="card-body small text-secondary">
        <i class="bi bi-lock me-1"></i>모임에 참여하면 글을 쓸 수 있어요. 댓글은 누구나 쓸 수 있어요.
      </div></div>

      <div class="d-flex justify-content-between align-items-center mb-2" data-test="post-list-head">
        <h6 class="fw-bold mb-0">글 목록 <span class="text-moi">{{ challenge.post_count }}</span></h6>
        <select v-model="postFilter.relevance" class="form-select form-select-sm w-auto" aria-label="글 거르기">
          <option value="">전체 글</option>
          <option value="related">관련도 높음</option>
          <option value="unrelated">관련도 낮음</option>
          <option value="unknown">AI가 확인하지 못함</option>
        </select>
      </div>
      <p v-if="postsError" class="text-danger small">{{ postsError }}</p>
      <div class="list-group">
        <RouterLink v-for="p in posts.results" :key="p.id" :to="{ name: 'challenge-post', params: { id, postId: p.id } }"
                    class="list-group-item list-group-item-action d-flex gap-3 align-items-start">
          <UserAvatar :user="p.author" :size="36" />
          <div class="flex-grow-1 min-w-0">
            <div class="d-flex justify-content-between gap-2">
              <span class="fw-semibold text-truncate">{{ p.title }}</span>
              <span v-if="p.is_private" class="badge text-bg-secondary"><i class="bi bi-lock me-1"></i>비공개</span>
              <RelevanceBadge v-else :relevance="p.relevance" :label="p.relevance_display" />
            </div>
            <p class="small text-secondary mb-1 text-truncate">{{ p.content }}</p>
            <div class="small text-secondary">
              {{ p.author.nickname || p.author.username }} · {{ relativeTime(p.created_at) }}
              <span v-if="p.images?.length" class="ms-2" data-test="post-image-count"><i class="bi bi-image me-1" aria-label="사진"></i>{{ p.images.length }}</span>
              <template v-if="!p.is_private">
                <span class="ms-2"><i class="bi bi-chat me-1"></i>{{ p.comment_count }}</span>
                <span class="ms-2"><i class="bi me-1 text-like" :class="p.is_liked ? 'bi-heart-fill' : 'bi-heart'"></i>{{ p.like_count }}</span>
              </template>
            </div>
          </div>
          <img v-if="p.images?.length" :src="p.images[0].url" alt="" class="post-thumb" loading="lazy" />
        </RouterLink>
        <div v-if="!posts.results.length && !postsError" class="list-group-item small text-secondary text-center py-4">아직 글이 없어요.</div>
      </div>
      <Pagination :page="postFilter.page" :has-next="!!posts.next" :has-prev="!!posts.previous" @change="(p) => (postFilter.page = p)" />
      </template>
    </div>

    <!-- 참여자: 넓은 화면은 오른쪽, 좁은 화면은 요약 바로 아래 -->
    <div class="area-members" data-test="members">
      <div class="card member-card"><div class="card-body">
        <div class="mb-2">
          <h6 v-if="challenge.is_solo" class="fw-bold mb-0" data-test="solo-label"><i class="bi bi-person me-1"></i>혼자 하는 챌린지</h6>
          <h6 v-else class="fw-bold mb-0">
            멤버 <span class="text-moi">{{ members.length }}</span>
            <span class="text-secondary fw-normal ms-1">/ {{ challenge.max_members ? `${challenge.max_members}명` : '제한 없음' }}</span>
          </h6>
        </div>
        <template v-if="seatsLeft !== null && !challenge.is_solo">
          <div class="progress mb-1" style="height: 6px">
            <div class="progress-bar" :class="{ 'bg-danger': seatsLeft <= 0 }"
                 :style="{ width: `${Math.min(100, (members.length / challenge.max_members) * 100)}%` }"></div>
          </div>
          <p class="small mb-3" :class="seatsLeft > 0 ? 'text-secondary' : 'text-negative fw-semibold'">
            {{ seatsLeft > 0 ? `${seatsLeft}자리 남았어요` : '정원이 다 찼어요' }}
          </p>
        </template>
        <ul class="list-unstyled mb-0 member-list">
          <li v-for="m in members" :key="m.id" class="d-flex align-items-center gap-2 py-2">
            <UserAvatar :user="m.user" :size="30" />
            <UserLink :user="m.user" class="text-reset fw-semibold small" />
            <span v-if="!challenge.is_solo && m.user.id === challenge.creator.id" class="badge text-bg-warning ms-auto">방장</span>
          </li>
        </ul>
      </div></div>
    </div>
  </div>
</template>

<style scoped>
.layout {
  display: grid; gap: 1.5rem; grid-template-columns: minmax(0, 1fr);
  grid-template-areas: 'summary' 'members' 'main';
}
.area-summary { grid-area: summary; }
.area-members { grid-area: members; }
.area-main { grid-area: main; }
@media (min-width: 992px) {
  .member-card { position: sticky; top: 90px; }
  .layout { grid-template-columns: minmax(0, 2fr) minmax(0, 1fr); grid-template-rows: auto 1fr; grid-template-areas: 'summary members' 'main members'; }
}
/* 좁은 화면에서는 멤버가 많아도 게시판·캘린더가 멀어지지 않게 */
@media (max-width: 991.98px) {
  .member-list { max-height: 11.5rem; overflow-y: auto; }
}
.info {
  background: var(--moi-well); border-radius: var(--moi-radius); padding: 0.75rem 0.85rem; height: 100%;
  display: flex; flex-direction: column; gap: 0.15rem;
}
.info i { color: var(--moi-primary); font-size: 1.05rem; }
.info .label { font-size: 0.75rem; color: var(--moi-text-sub); }
.info strong { font-size: 0.92rem; word-break: keep-all; }
.composer { border-color: var(--moi-border-strong); }
.post-thumb { width: 56px; height: 56px; object-fit: cover; border-radius: var(--moi-radius); flex-shrink: 0; align-self: center; }
.notice { background: var(--moi-well); border-radius: var(--moi-radius); padding: 0.6rem 0.8rem; }
.min-w-0 { min-width: 0; }
.progress-bar.bg-danger { background-color: var(--moi-negative) !important; }
.ended-box { background: var(--moi-well); border: 1px solid var(--moi-border-strong); border-radius: var(--moi-radius); padding: 0.85rem 1rem; }
.tabs-anchor { scroll-margin-top: 80px; } /* 위쪽 메뉴에 가리지 않게 */
</style>
