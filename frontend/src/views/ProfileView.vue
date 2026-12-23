<script setup>
import UserAvatar from '@/components/UserAvatar.vue'
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { fetchFollowers, fetchFollowings, fetchProfile, follow, unfollow } from '@/api/accounts'
import { fetchAuthoredPosts, fetchChallenges } from '@/api/challenges'
import UserLink from '@/components/UserLink.vue'
import ChallengeCard from '@/components/ChallengeCard.vue'
import LoadState from '@/components/LoadState.vue'
import Pagination from '@/components/Pagination.vue'
import TypeCharacter from '@/components/TypeCharacter.vue'
import { errorMessage, loadErrorMessage } from '@/utils/error'
import { relativeTime } from '@/utils/format'
import { useLoader } from '@/composables/useLoader'
import { showAlert } from '@/utils/dialog'

const route = useRoute()
const auth = useAuthStore()
const profile = ref(null)
const emptyPage = () => ({ results: [], next: null, previous: null, count: 0 })
const challenges = ref(emptyPage())
const challengePage = ref(1)
// 프로필 아래 목록 (12/19 회의 프로필 1·2·4): 참여한 챌린지 / 만든 챌린지 / 좋아요한 챌린지(내 프로필만) / 작성한 글
const TABS = [
  { key: 'joined', label: '참여한 챌린지', empty: '참여 중인 챌린지가 없어요.' },
  { key: 'created', label: '만든 챌린지', empty: '만든 챌린지가 없어요.' },
  { key: 'liked', label: '좋아요한 챌린지', empty: '하트를 누른 챌린지가 없어요.', mine: true },
  { key: 'posts', label: '작성한 글', empty: '챌린지 게시판에 쓴 글이 없어요.' },
]
const tab = ref('joined')
const isMe = computed(() => !!auth.user && auth.user.username === route.params.username)
const tabs = computed(() => TABS.filter((t) => !t.mine || isMe.value))
const currentTab = computed(() => TABS.find((t) => t.key === tab.value))
const people = ref(null) // { kind: 'followers' | 'followings', title, list }
const followBusy = ref(false)

// 주소의 아이디가 빠르게 바뀌어도 마지막 사용자 정보만 반영
const { error: profileError, missing, run: runProfile } = useLoader((e) => loadErrorMessage(e, '사용자'))
const { error: challengesError, run: runChallenges } = useLoader('목록을 불러오지 못했어요.')

async function loadProfile() {
  people.value = null
  const res = await runProfile(() => fetchProfile(route.params.username))
  if (res) profile.value = res.data
  else if (profileError.value) profile.value = null
}

async function loadChallenges() {
  const username = route.params.username
  const page = challengePage.value
  const request = {
    joined: () => fetchChallenges({ member: username, page }),
    created: () => fetchChallenges({ creator: username, page }),
    liked: () => fetchChallenges({ liked: true, page }),
    posts: () => fetchAuthoredPosts(username, page),
  }[tab.value]
  const res = await runChallenges(request)
  if (res) challenges.value = res.data
}

const retry = () => Promise.all([loadProfile(), loadChallenges()])

function chooseTab(key) {
  if (tab.value === key) return
  tab.value = key
  challenges.value = emptyPage()
  resetPage(challengePage, loadChallenges)
}

// 위쪽 '챌린지' 숫자를 누르면 참여한 챌린지 목록으로 (팔로워·팔로잉 숫자와 같은 동작)
const tabList = ref(null)
async function showJoined() {
  chooseTab('joined')
  await nextTick()
  tabList.value?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
}

const snippet = (text) => (text.length > 80 ? `${text.slice(0, 80)}…` : text)

async function toggleFollow() {
  if (followBusy.value) return
  followBusy.value = true
  try {
    if (profile.value.is_following) await unfollow(profile.value.username)
    else await follow(profile.value.username)
    const { data } = await fetchProfile(profile.value.username)
    profile.value = data
    if (people.value) await showPeople(people.value.kind, true) // 열어 둔 팔로워 목록에도 바로 반영
  } catch (e) {
    showAlert(errorMessage(e))
  } finally {
    followBusy.value = false
  }
}

async function showPeople(kind, refresh = false) {
  const fn = kind === 'followers' ? fetchFollowers : fetchFollowings
  try {
    const { data } = await fn(profile.value.username)
    if (refresh && people.value?.kind !== kind) return // 다시 불러오는 사이 닫거나 다른 목록을 연 경우
    people.value = { kind, title: kind === 'followers' ? '팔로워' : '팔로잉', list: data }
  } catch (e) {
    showAlert(errorMessage(e))
  }
}

// 다른 사용자로 바뀌면 목록을 첫 쪽부터 (쪽 번호가 이미 1이면 직접 불러옴)
function resetPage(page, load) {
  if (page.value === 1) load()
  else page.value = 1
}

watch(() => route.params.username, (username) => {
  if (!username) return // 다른 화면으로 나가는 중
  loadProfile()
  tab.value = 'joined'
  challenges.value = emptyPage()
  resetPage(challengePage, loadChallenges)
}, { immediate: true })
watch(challengePage, loadChallenges)
</script>

<template>
  <p v-if="missing" class="text-secondary">{{ profileError }}</p>
  <LoadState v-else-if="profileError" :error="profileError" @retry="retry" />
  <div v-else-if="profile">
    <div class="card mb-4 profile-card"><div class="card-body p-4 d-flex flex-wrap align-items-center gap-4">
      <UserAvatar :user="profile" :size="72" />
      <div class="flex-grow-1">
        <h4 class="page-title mb-1">{{ profile.nickname || profile.username }}</h4>
        <p class="text-secondary small mb-2">@{{ profile.username }}</p>
        <p class="mb-2">{{ profile.bio }}</p>
        <span v-if="profile.spending_type" class="badge badge-primary-soft d-inline-flex align-items-center gap-1">
          <TypeCharacter :code="profile.spending_type.code" :name="profile.spending_type.name" :size="22" />
          {{ profile.spending_type.name }} · {{ profile.spending_type.code }}
        </span>
      </div>
      <div class="d-flex gap-2 text-center">
        <a href="#" class="text-reset text-decoration-none count-box" @click.prevent="showPeople('followers')">
          <div class="fw-bold fs-5">{{ profile.follower_count }}</div><div class="small text-secondary">팔로워</div>
        </a>
        <a href="#" class="text-reset text-decoration-none count-box" @click.prevent="showPeople('followings')">
          <div class="fw-bold fs-5">{{ profile.following_count }}</div><div class="small text-secondary">팔로잉</div>
        </a>
        <a href="#" class="text-reset text-decoration-none count-box" data-test="count-challenges" @click.prevent="showJoined">
          <div class="fw-bold fs-5">{{ profile.challenge_count }}</div><div class="small text-secondary">챌린지</div>
        </a>
      </div>
      <div v-if="auth.isLoggedIn && auth.user?.username !== profile.username">
        <button type="button" class="btn" :class="profile.is_following ? 'btn-outline-secondary' : 'btn-moi'" :disabled="followBusy" @click="toggleFollow">
          {{ profile.is_following ? '팔로잉' : '팔로우' }}
        </button>
      </div>
      <RouterLink v-else-if="auth.user?.username === profile.username" to="/settings" class="btn btn-outline-secondary">
        프로필 수정
      </RouterLink>
    </div></div>

    <div v-if="people" class="card mb-4" data-test="people"><div class="card-body">
      <div class="d-flex justify-content-between">
        <h6 class="fw-bold">{{ people.title }}</h6>
        <button class="btn-close" @click="people = null"></button>
      </div>
      <p v-if="!people.list.length" class="small text-secondary mb-0">아직 없어요.</p>
      <ul v-else class="list-unstyled mb-0 people-list">
        <li v-for="u in people.list" :key="u.id" class="d-flex align-items-center gap-2 py-2">
          <UserAvatar :user="u" :size="32" />
          <UserLink :user="u" />
          <span v-if="u.nickname" class="small text-secondary">@{{ u.username }}</span>
        </li>
      </ul>
    </div></div>

    <ul ref="tabList" class="nav nav-pills mb-3 profile-tabs" role="tablist" data-test="profile-tabs">
      <li v-for="t in tabs" :key="t.key" class="nav-item">
        <button type="button" class="nav-link" :class="{ active: tab === t.key }" role="tab" :aria-selected="tab === t.key"
                :data-test="`tab-${t.key}`" @click="chooseTab(t.key)">
          {{ t.label }}<i v-if="t.mine" class="bi bi-lock ms-1 small" title="나만 보여요"></i>
        </button>
      </li>
    </ul>
    <p v-if="challengesError" class="text-danger small">{{ challengesError }}</p>
    <div v-if="tab === 'posts'" class="list-group mb-4" data-test="authored-posts">
      <RouterLink v-for="p in challenges.results" :key="p.id" :to="{ name: 'challenge-post', params: { id: p.challenge, postId: p.id } }"
                  class="list-group-item list-group-item-action">
        <div class="d-flex justify-content-between gap-2">
          <span class="fw-semibold">{{ p.title }} <span v-if="p.is_private" class="badge text-bg-light">나만 보기</span></span>
          <span class="small text-secondary text-nowrap">{{ relativeTime(p.created_at) }}</span>
        </div>
        <div class="small text-secondary">{{ snippet(p.content) }}</div>
        <div class="small mt-1"><i class="bi bi-trophy me-1"></i>{{ p.challenge_title }}
          <span class="text-secondary ms-2"><i class="bi bi-heart me-1"></i>{{ p.like_count }} <i class="bi bi-chat ms-2 me-1"></i>{{ p.comment_count }}</span></div>
      </RouterLink>
    </div>
    <div v-else class="row g-3 mb-4">
      <div v-for="c in challenges.results" :key="c.id" class="col-md-4"><ChallengeCard :challenge="c" :viewer-prefix="isMe ? '' : '나도 '" /></div>
    </div>
    <p v-if="!challenges.results.length && !challengesError" class="small text-secondary" data-test="tab-empty">{{ currentTab.empty }}</p>
    <Pagination :page="challengePage" :has-next="!!challenges.next" :has-prev="!!challenges.previous" @change="(p) => (challengePage = p)" />
  </div>
</template>

<style scoped>
.count-box { background: var(--moi-well); border-radius: var(--moi-radius); padding: 0.5rem 0.9rem; min-width: 72px; }
a.count-box:hover { background: var(--moi-primary-soft); }
.people-list li + li { border-top: 1px solid var(--moi-border); }
.profile-tabs { scroll-margin-top: 84px; } /* 위에 붙은 메뉴에 가리지 않게 */
</style>
