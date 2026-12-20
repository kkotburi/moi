<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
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
const router = useRouter()
const categories = ref([])
const recommended = ref([])
const ORDERINGS = ['latest', 'popular', 'members', 'start']
// 고른 조건을 주소에 남겨, 상세에 갔다가 뒤로 와도 그대로 보이게 함
// 홈 '참여 중인 챌린지'에서 오면(?joined=true) 내가 참여한 챌린지를 모집 여부와 상관없이 보여 줌
function fromQuery(query) {
  const joined = query.joined === 'true' && auth.isLoggedIn
  return {
    category: Number(query.category) || '', q: typeof query.q === 'string' ? query.q : '',
    ordering: ORDERINGS.includes(query.ordering) ? query.ordering : 'latest',
    recruiting: query.recruiting ? query.recruiting === 'true' : !joined,
    joined, page: Math.max(1, Math.floor(Number(query.page)) || 1),
  }
}
function toQuery(f) {
  const query = {}
  if (f.category) query.category = String(f.category)
  if (f.q) query.q = f.q
  if (f.ordering !== 'latest') query.ordering = f.ordering
  if (f.joined) query.joined = 'true'
  if (f.recruiting === f.joined) query.recruiting = String(f.recruiting) // 기본값(참여한 것 볼 때 꺼짐, 아니면 켜짐)과 다를 때만
  if (f.page > 1) query.page = String(f.page)
  return query
}
const filters = reactive(fromQuery(route.query))
const keyword = ref(filters.q)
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
  setFilter({ q: keyword.value.trim() })
}

onMounted(async () => {
  try {
    categories.value = (await fetchCategories()).data
    if (auth.isLoggedIn) recommended.value = (await fetchRecommendations(3)).data
  } catch { /* 추천·카테고리 칩은 비워 두고 목록만 보여 줌 */ }
})
// 조건을 바꾸면 첫 쪽부터
function setFilter(changes) {
  Object.assign(filters, changes, { page: 1 })
}
// '내가 참여한'을 켜면 모집이 끝난 것도 보이게 '참여 가능한 것만'을 끔
function toggleJoined(event) {
  const joined = event.target.checked
  setFilter(joined ? { joined, recruiting: false } : { joined })
}
watch(() => ({ ...filters }), (now) => {
  router.replace({ query: toQuery(now) })
  load()
})
// 메뉴의 '챌린지'를 다시 누르는 등 주소만 바뀌면 조건을 주소에 맞춤
watch(() => route.query, (query) => {
  if (route.name !== 'challenges') return // 다른 화면으로 가는 중
  const next = fromQuery(query)
  if (JSON.stringify(toQuery(next)) === JSON.stringify(toQuery(filters))) return
  Object.assign(filters, next)
  keyword.value = next.q
})
load()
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
      <div v-for="c in recommended" :key="c.id" class="col-md-4"><ChallengeCard :challenge="c" /></div>
    </div>
  </section>

  <div class="card mb-4"><div class="card-body">
    <div class="chips mb-3">
      <button class="chip" :class="{ active: filters.category === '' }" @click="setFilter({ category: '' })">전체</button>
      <button v-for="c in categories" :key="c.id" class="chip" :class="{ active: filters.category === c.id }"
              @click="setFilter({ category: c.id })">{{ c.name }}</button>
    </div>
    <div class="d-flex flex-wrap gap-2 align-items-center">
      <form class="search flex-grow-1" @submit.prevent="search">
        <i class="bi bi-search"></i>
        <input v-model="keyword" class="form-control" placeholder="챌린지 이름이나 목표로 검색" />
      </form>
      <select :value="filters.ordering" class="form-select w-auto" aria-label="정렬" data-test="ordering" @change="setFilter({ ordering: $event.target.value })">
        <option value="latest">최신순</option>
        <option value="popular">인기순</option>
        <option value="members">멤버 많은 순</option>
        <option value="start">시작일 순</option>
      </select>
      <div class="form-check form-switch mb-0 ms-1">
        <input id="recruiting" :checked="filters.recruiting" type="checkbox" class="form-check-input" @change="setFilter({ recruiting: $event.target.checked })" />
        <label for="recruiting" class="form-check-label small">참여 가능한 것만</label>
      </div>
      <div v-if="auth.isLoggedIn" class="form-check form-switch mb-0 ms-1">
        <input id="joined" :checked="filters.joined" type="checkbox" class="form-check-input" @change="toggleJoined" />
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
