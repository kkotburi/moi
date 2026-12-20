<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { fetchChallenges, fetchRecommendations } from '@/api/challenges'
import { fetchCategories } from '@/api/ledger'
import PageHeader from '@/components/PageHeader.vue'
import ChallengeCard from '@/components/ChallengeCard.vue'
import Pagination from '@/components/Pagination.vue'
import EmptyState from '@/components/EmptyState.vue'
import LoadState from '@/components/LoadState.vue'
import { useLoader } from '@/composables/useLoader'

const auth = useAuthStore()
const route = useRoute()
const categories = ref([])
const recommended = ref([])
// 홈 '참여 중인 챌린지'에서 오면(?joined=true) 내가 참여한 챌린지를 모집 여부와 상관없이 보여 줌
const fromJoined = route.query.joined === 'true' && auth.isLoggedIn
const filters = reactive({ category: '', q: '', ordering: 'latest', recruiting: !fromJoined, joined: fromJoined, page: 1 })
const keyword = ref('')
const data = ref({ results: [], next: null, previous: null, count: 0 })

const { loading, error, run } = useLoader()

async function load() {
  const params = { ordering: filters.ordering, page: filters.page }
  if (filters.category) params.category = filters.category
  if (filters.q) params.q = filters.q
  if (filters.recruiting) params.recruiting = 'true'
  if (filters.joined) params.joined = 'true'
  const res = await run(() => fetchChallenges(params))
  if (res) data.value = res.data
}

function search() {
  filters.q = keyword.value.trim()
  filters.page = 1
}

onMounted(async () => {
  try {
    categories.value = (await fetchCategories()).data
    if (auth.isLoggedIn) recommended.value = (await fetchRecommendations(3)).data
  } catch { /* 추천·카테고리 칩은 비워 두고 목록만 보여 줌 */ }
})
watch(() => [filters.category, filters.ordering, filters.recruiting, filters.joined], () => { filters.page = 1 })
watch(() => ({ ...filters }), load, { immediate: true, deep: true })
</script>

<template>
  <PageHeader title="절약 챌린지" icon="bi-flag" subtitle="목표를 정하고 모임에서 함께 인증하며 아껴요">
    <RouterLink v-if="auth.isLoggedIn" to="/challenges/recommend" class="btn btn-outline-secondary"><i class="bi bi-stars me-1"></i>AI 챌린지 추천</RouterLink>
    <RouterLink v-if="auth.isLoggedIn" to="/challenges/plan" class="btn btn-outline-secondary"><i class="bi bi-calculator me-1"></i>시뮬레이션</RouterLink>
    <RouterLink v-if="auth.isLoggedIn" to="/challenges/new" class="btn btn-moi"><i class="bi bi-plus-lg me-1"></i>챌린지 만들기</RouterLink>
  </PageHeader>

  <section v-if="recommended.length" class="recommend mb-4">
    <div class="d-flex align-items-center gap-2 mb-3">
      <i class="bi bi-stars text-moi"></i>
      <h6 class="fw-bold mb-0" data-test="recommended">나에게 맞는 추천 챌린지</h6>
      <span class="small text-secondary">최근 30일 소비 기록과 소비 MBTI 기준</span>
    </div>
    <div class="row g-3">
      <div v-for="c in recommended" :key="c.id" class="col-md-4">
        <ChallengeCard :challenge="c" />
        <p v-if="c.reason" class="small text-secondary mt-1 mb-0" data-test="recommend-reason"><i class="bi bi-lightbulb me-1"></i>{{ c.reason }}</p>
      </div>
    </div>
  </section>

  <div class="card mb-4"><div class="card-body">
    <div class="chips mb-3">
      <button class="chip" :class="{ active: filters.category === '' }" @click="filters.category = ''">전체</button>
      <button v-for="c in categories" :key="c.id" class="chip" :class="{ active: filters.category === c.id }"
              @click="filters.category = c.id">{{ c.name }}</button>
    </div>
    <div class="d-flex flex-wrap gap-2 align-items-center">
      <form class="search flex-grow-1" @submit.prevent="search">
        <i class="bi bi-search"></i>
        <input v-model="keyword" class="form-control" placeholder="챌린지 이름이나 목표로 검색" />
      </form>
      <select v-model="filters.ordering" class="form-select w-auto">
        <option value="latest">최신순</option>
        <option value="popular">인기순</option>
        <option value="members">멤버 많은 순</option>
        <option value="start">시작일 순</option>
      </select>
      <div class="form-check form-switch mb-0 ms-1">
        <input id="recruiting" v-model="filters.recruiting" type="checkbox" class="form-check-input" />
        <label for="recruiting" class="form-check-label small">참여 가능한 것만</label>
      </div>
      <div v-if="auth.isLoggedIn" class="form-check form-switch mb-0 ms-1">
        <input id="joined" v-model="filters.joined" type="checkbox" class="form-check-input" />
        <label for="joined" class="form-check-label small">내가 참여한</label>
      </div>
    </div>
  </div></div>

  <LoadState :loading="loading" :error="error" @retry="load">
    <p class="small text-secondary mb-2">챌린지 <strong class="text-dark">{{ data.count }}</strong>개</p>
    <div v-if="data.results.length" class="row g-3">
      <div v-for="c in data.results" :key="c.id" class="col-md-6 col-lg-4"><ChallengeCard :challenge="c" /></div>
    </div>
    <EmptyState v-else icon="bi-flag" message="조건에 맞는 챌린지가 없어요.">
      <RouterLink v-if="auth.isLoggedIn" to="/challenges/new" class="btn btn-sm btn-moi">직접 만들어 보기</RouterLink>
    </EmptyState>
    <Pagination :page="filters.page" :has-next="!!data.next" :has-prev="!!data.previous" @change="(p) => (filters.page = p)" />
  </LoadState>
</template>

<style scoped>
.recommend { background: linear-gradient(180deg, #eef3ff 0%, rgba(238, 243, 255, 0) 100%); border-radius: 20px; padding: 1.25rem; }
</style>
