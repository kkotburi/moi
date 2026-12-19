<script setup>
import UserAvatar from '@/components/UserAvatar.vue'
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { fetchFollowers, fetchFollowings, fetchProfile, follow, unfollow } from '@/api/accounts'
import { fetchPosts } from '@/api/posts'
import { fetchChallenges } from '@/api/challenges'
import UserLink from '@/components/UserLink.vue'
import ChallengeCard from '@/components/ChallengeCard.vue'
import Pagination from '@/components/Pagination.vue'
import TypeCharacter from '@/components/TypeCharacter.vue'
import { dateTime } from '@/utils/format'
import { errorMessage } from '@/utils/error'
import { useLoader } from '@/composables/useLoader'

const route = useRoute()
const auth = useAuthStore()
const profile = ref(null)
const emptyPage = () => ({ results: [], next: null, previous: null, count: 0 })
const posts = ref(emptyPage())
const challenges = ref(emptyPage())
const postPage = ref(1)
const challengePage = ref(1)
const people = ref(null) // { title, list }
const notFound = ref(false)
const followBusy = ref(false)

// 주소의 아이디가 빠르게 바뀌어도 마지막 사용자 정보만 반영
const { error: profileError, run: runProfile } = useLoader()
const { error: postsError, run: runPosts } = useLoader('작성한 글을 불러오지 못했어요.')
const { error: challengesError, run: runChallenges } = useLoader('만든 챌린지를 불러오지 못했어요.')

async function loadProfile() {
  notFound.value = false
  people.value = null
  const res = await runProfile(() => fetchProfile(route.params.username))
  if (res) profile.value = res.data
  else if (profileError.value) {
    profile.value = null
    notFound.value = true
  }
}

async function loadPosts() {
  const res = await runPosts(() => fetchPosts({ author: route.params.username, page: postPage.value }))
  if (res) posts.value = res.data
}

async function loadChallenges() {
  const res = await runChallenges(() => fetchChallenges({ creator: route.params.username, page: challengePage.value }))
  if (res) challenges.value = res.data
}

async function toggleFollow() {
  if (followBusy.value) return
  followBusy.value = true
  try {
    if (profile.value.is_following) await unfollow(profile.value.username)
    else await follow(profile.value.username)
    const { data } = await fetchProfile(profile.value.username)
    profile.value = data
  } catch (e) {
    alert(errorMessage(e))
  } finally {
    followBusy.value = false
  }
}

async function showPeople(kind) {
  const fn = kind === 'followers' ? fetchFollowers : fetchFollowings
  try {
    const { data } = await fn(profile.value.username)
    people.value = { title: kind === 'followers' ? '팔로워' : '팔로잉', list: data }
  } catch (e) {
    alert(errorMessage(e))
  }
}

// 다른 사용자로 바뀌면 두 목록을 첫 쪽부터 (쪽 번호가 이미 1이면 직접 불러옴)
function resetPage(page, load) {
  if (page.value === 1) load()
  else page.value = 1
}

watch(() => route.params.username, (username) => {
  if (!username) return // 다른 화면으로 나가는 중
  loadProfile()
  resetPage(postPage, loadPosts)
  resetPage(challengePage, loadChallenges)
}, { immediate: true })
watch(postPage, loadPosts)
watch(challengePage, loadChallenges)
</script>

<template>
  <p v-if="notFound" class="text-secondary">사용자를 찾을 수 없어요.</p>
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
        <div class="count-box"><div class="fw-bold fs-5">{{ profile.post_count }}</div><div class="small text-secondary">글</div></div>
        <div class="count-box"><div class="fw-bold fs-5">{{ profile.challenge_count }}</div><div class="small text-secondary">챌린지</div></div>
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

    <div v-if="people" class="card mb-4"><div class="card-body">
      <div class="d-flex justify-content-between">
        <h6 class="fw-bold">{{ people.title }}</h6>
        <button class="btn-close" @click="people = null"></button>
      </div>
      <p v-if="!people.list.length" class="small text-secondary mb-0">아직 없어요.</p>
      <span v-for="u in people.list" :key="u.id" class="me-3"><UserLink :user="u" /></span>
    </div></div>

    <h6 class="fw-bold">만든 챌린지</h6>
    <p v-if="challengesError" class="text-danger small">{{ challengesError }}</p>
    <div class="row g-3 mb-4">
      <div v-for="c in challenges.results" :key="c.id" class="col-md-4"><ChallengeCard :challenge="c" /></div>
      <p v-if="!challenges.results.length && !challengesError" class="small text-secondary">만든 챌린지가 없어요.</p>
      <Pagination :page="challengePage" :has-next="!!challenges.next" :has-prev="!!challenges.previous" @change="(p) => (challengePage = p)" />
    </div>

    <h6 class="fw-bold">작성한 글</h6>
    <p v-if="postsError" class="text-danger small">{{ postsError }}</p>
    <ul class="list-group">
      <RouterLink v-for="p in posts.results" :key="p.id" :to="{ name: 'post', params: { id: p.id } }"
                  class="list-group-item list-group-item-action d-flex justify-content-between">
        <span>{{ p.title }}</span><span class="small text-secondary">{{ dateTime(p.created_at) }}</span>
      </RouterLink>
      <li v-if="!posts.results.length && !postsError" class="list-group-item small text-secondary">작성한 글이 없어요.</li>
    </ul>
    <Pagination :page="postPage" :has-next="!!posts.next" :has-prev="!!posts.previous" @change="(p) => (postPage = p)" />
  </div>
</template>

<style scoped>
.profile-card { border-top: 4px solid var(--moi-primary); }
.count-box { background: #f5f7fb; border-radius: 12px; padding: 0.5rem 0.9rem; min-width: 72px; }
a.count-box:hover { background: var(--moi-primary-soft); }
</style>
