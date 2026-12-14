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
import { dateTime } from '@/utils/format'
import { errorMessage } from '@/utils/error'

const route = useRoute()
const auth = useAuthStore()
const profile = ref(null)
const posts = ref([])
const challenges = ref([])
const people = ref(null) // { title, list }
const notFound = ref(false)

async function load() {
  const username = route.params.username
  notFound.value = false
  people.value = null
  try {
    const { data } = await fetchProfile(username)
    profile.value = data
  } catch {
    notFound.value = true
    return
  }
  const [p, c] = await Promise.all([fetchPosts({ author: username }), fetchChallenges({ creator: username })])
  posts.value = p.data.results
  challenges.value = c.data.results
}

async function toggleFollow() {
  try {
    if (profile.value.is_following) await unfollow(profile.value.username)
    else await follow(profile.value.username)
    const { data } = await fetchProfile(profile.value.username)
    profile.value = data
  } catch (e) {
    alert(errorMessage(e))
  }
}

async function showPeople(kind) {
  const fn = kind === 'followers' ? fetchFollowers : fetchFollowings
  const { data } = await fn(profile.value.username)
  people.value = { title: kind === 'followers' ? '팔로워' : '팔로잉', list: data }
}

watch(() => route.params.username, load, { immediate: true })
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
        <span v-if="profile.spending_type" class="badge badge-primary-soft"><i class="bi bi-person-badge me-1"></i>
          {{ profile.spending_type.code }} · {{ profile.spending_type.name }}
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
        <button class="btn" :class="profile.is_following ? 'btn-outline-secondary' : 'btn-moi'" @click="toggleFollow">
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
    <div class="row g-3 mb-4">
      <div v-for="c in challenges" :key="c.id" class="col-md-4"><ChallengeCard :challenge="c" /></div>
      <p v-if="!challenges.length" class="small text-secondary">만든 챌린지가 없어요.</p>
    </div>

    <h6 class="fw-bold">작성한 글</h6>
    <ul class="list-group">
      <RouterLink v-for="p in posts" :key="p.id" :to="{ name: 'post', params: { id: p.id } }"
                  class="list-group-item list-group-item-action d-flex justify-content-between">
        <span>{{ p.title }}</span><span class="small text-secondary">{{ dateTime(p.created_at) }}</span>
      </RouterLink>
      <li v-if="!posts.length" class="list-group-item small text-secondary">작성한 글이 없어요.</li>
    </ul>
  </div>
</template>

<style scoped>
.profile-card { border-top: 4px solid var(--moi-primary); }
.count-box { background: #f5f7fb; border-radius: 12px; padding: 0.5rem 0.9rem; min-width: 72px; }
a.count-box:hover { background: var(--moi-primary-soft); }
</style>
