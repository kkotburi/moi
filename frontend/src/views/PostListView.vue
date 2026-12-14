<script setup>
import { reactive, ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { fetchPosts } from '@/api/posts'
import UserAvatar from '@/components/UserAvatar.vue'
import PageHeader from '@/components/PageHeader.vue'
import Pagination from '@/components/Pagination.vue'
import EmptyState from '@/components/EmptyState.vue'
import { relativeTime } from '@/utils/format'
import LoadState from '@/components/LoadState.vue'
import { useLoader } from '@/composables/useLoader'

const auth = useAuthStore()
const filters = reactive({ q: '', ordering: 'latest', following: false, page: 1 })
const keyword = ref('')
const data = ref({ results: [], next: null, previous: null, count: 0 })
const TABS = [
  { value: 'latest', label: '최신' },
  { value: 'likes', label: '좋아요 많은' },
  { value: 'comments', label: '댓글 많은' },
]

const { loading, error, run } = useLoader()

async function load() {
  const params = { ordering: filters.ordering, page: filters.page }
  if (filters.q) params.q = filters.q
  if (filters.following) params.following = 'true'
  const res = await run(() => fetchPosts(params))
  if (res) data.value = res.data
}

function search() {
  filters.q = keyword.value.trim()
  filters.page = 1
}

watch(() => [filters.ordering, filters.following], () => { filters.page = 1 })
watch(() => ({ ...filters }), load, { immediate: true, deep: true })
</script>

<template>
  <PageHeader title="커뮤니티" icon="bi-chat-dots" subtitle="절약 팁과 소비 고민을 나누는 공간이에요">
    <RouterLink v-if="auth.isLoggedIn" to="/community/new" class="btn btn-moi"><i class="bi bi-pencil-square me-1"></i>글쓰기</RouterLink>
  </PageHeader>

  <div class="card mb-3"><div class="card-body d-flex flex-wrap gap-2 align-items-center">
    <div class="chips">
      <button v-for="t in TABS" :key="t.value" class="chip" :class="{ active: filters.ordering === t.value }"
              @click="filters.ordering = t.value">{{ t.label }}</button>
    </div>
    <div v-if="auth.isLoggedIn" class="form-check form-switch mb-0 ms-1">
      <input id="following" v-model="filters.following" type="checkbox" class="form-check-input" />
      <label for="following" class="form-check-label small">팔로우한 사람 글만</label>
    </div>
    <form class="search ms-md-auto flex-grow-1 flex-md-grow-0" style="min-width: 260px" @submit.prevent="search">
      <i class="bi bi-search"></i>
      <input v-model="keyword" class="form-control" placeholder="제목·내용 검색" />
    </form>
  </div></div>

  <p v-if="filters.q" class="small text-secondary mb-2">
    '<strong class="text-dark">{{ filters.q }}</strong>' 검색 결과 {{ data.count }}건
    <a href="#" class="ms-2" @click.prevent="keyword = ''; search()">지우기</a>
  </p>

  <LoadState :loading="loading" :error="error" @retry="load">
    <div v-if="data.results.length" class="list-group">
      <RouterLink v-for="post in data.results" :key="post.id" :to="{ name: 'post', params: { id: post.id } }"
                  class="list-group-item list-group-item-action post-row">
        <UserAvatar :user="post.author" :size="40" />
        <div class="flex-grow-1 min-w-0">
          <div class="fw-bold text-truncate title">{{ post.title }}</div>
          <p class="small text-secondary text-truncate mb-1">{{ post.content }}</p>
          <div class="small text-secondary">{{ post.author.nickname || post.author.username }} · {{ relativeTime(post.created_at) }}</div>
        </div>
        <div class="counts">
          <span :class="{ 'text-negative': post.like_count }"><i class="bi bi-heart"></i>{{ post.like_count }}</span>
          <span><i class="bi bi-chat"></i>{{ post.comment_count }}</span>
        </div>
      </RouterLink>
    </div>
    <EmptyState v-else icon="bi-chat-dots" message="아직 글이 없어요.">
      <RouterLink v-if="auth.isLoggedIn" to="/community/new" class="btn btn-sm btn-moi">첫 글 쓰기</RouterLink>
    </EmptyState>
    <Pagination :page="filters.page" :has-next="!!data.next" :has-prev="!!data.previous" @change="(p) => (filters.page = p)" />
  </LoadState>
</template>

<style scoped>
.post-row { display: flex; gap: 0.9rem; align-items: center; }
.title { color: var(--moi-navy); }
.counts { display: flex; gap: 0.9rem; font-size: 0.85rem; color: var(--moi-text-sub); flex-shrink: 0; }
.counts i { margin-right: 0.25rem; }
.min-w-0 { min-width: 0; }
</style>
