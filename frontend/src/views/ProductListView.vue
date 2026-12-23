<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { fetchKinds, fetchProducts } from '@/api/prices'
import Pagination from '@/components/Pagination.vue'
import EmptyState from '@/components/EmptyState.vue'
import DataSource from '@/components/DataSource.vue'
import { won } from '@/utils/format'
import PageHeader from '@/components/PageHeader.vue'
import LoadState from '@/components/LoadState.vue'
import { useLoader } from '@/composables/useLoader'

const kinds = ref([])
const filters = reactive({ search: '', kind: '', page: 1 })
const keyword = ref('')
const data = ref({ results: [], next: null, previous: null })

const { loading, error, run } = useLoader()

async function load() {
  const params = { page: filters.page }
  if (filters.search) params.search = filters.search
  if (filters.kind) params.kind = filters.kind
  const res = await run(() => fetchProducts(params))
  if (res) data.value = res.data
}

function search() {
  filters.search = keyword.value.trim()
  filters.page = 1
}

onMounted(async () => {
  try { kinds.value = (await fetchKinds()).data } catch { /* 품목 필터만 비워 둠 */ }
})
watch(() => filters.kind, () => { filters.page = 1 })
watch(() => ({ ...filters }), load, { immediate: true, deep: true })
</script>

<template>
  <PageHeader title="생필품 시세" subtitle="대형마트·슈퍼·편의점·백화점에서 조사한 실제 판매 가격이에요. 상품을 누르면 매장 종류별 가격과 더 싼 상품을 볼 수 있어요." />

  <div class="d-flex flex-wrap gap-2 mb-3">
    <form class="d-flex gap-2" @submit.prevent="search">
      <input v-model="keyword" class="form-control form-control-sm" placeholder="상품·품목 검색 (예: 라면)" />
      <button class="btn btn-sm btn-outline-secondary text-nowrap">검색</button>
    </form>
    <select v-model="filters.kind" class="form-select form-select-sm w-auto">
      <option value="">전체 품목</option>
      <option v-for="k in kinds" :key="k.id" :value="k.id">{{ k.name }}</option>
    </select>
  </div>

  <LoadState :loading="loading" :error="error" @retry="load">
    <template v-if="data.results.length">
      <p class="small text-secondary mb-3">가격은 조사한 날 가장 싼 매장 종류의 보통 가격이에요.</p>
      <div class="products">
        <RouterLink v-for="p in data.results" :key="p.id" :to="{ name: 'product', params: { id: p.id } }" class="product" data-test="product">
          <span class="small fw-semibold text-secondary">{{ p.kind_name }}</span>
          <span class="name">{{ p.name }}</span>
          <span v-if="p.volume" class="small text-secondary">{{ p.volume }}{{ p.unit_display }}</span>
          <span class="bottom">
            <template v-if="p.latest">
              <strong class="price">{{ won(p.latest.price) }}</strong>
              <span class="small text-secondary">{{ p.latest.surveyed_on }} 조사</span>
            </template>
            <span v-else class="small text-secondary">아직 조사한 가격이 없어요</span>
          </span>
        </RouterLink>
      </div>
    </template>
    <EmptyState v-else icon="bi-basket"
                :message="filters.search || filters.kind ? '조건에 맞는 상품이 없어요. 다른 이름이나 품목으로 찾아보세요.' : '상품 데이터가 아직 없어요.'" />
    <Pagination :page="filters.page" :has-next="!!data.next" :has-prev="!!data.previous" @change="(p) => (filters.page = p)" />
  </LoadState>
  <DataSource :sources="['한국소비자원 참가격']" />
</template>

<style scoped>
.products { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 240px), 1fr)); gap: 1.75rem 1.5rem; margin-bottom: 1.5rem; }
.product {
  display: flex; flex-direction: column; gap: 2px; padding: 1rem 0.25rem 0.25rem;
  border-top: 1px solid var(--moi-border-strong); color: var(--moi-text); text-decoration: none;
}
.product:hover { border-color: var(--moi-primary); }
.product:hover .name { text-decoration: underline; }
.name { font-size: 1rem; font-weight: 600; color: var(--moi-navy); }
.bottom { display: flex; flex-direction: column; margin-top: auto; padding-top: 0.75rem; }
.price { font-size: 1.5rem; font-weight: 600; line-height: 1.3; color: var(--moi-navy); font-variant-numeric: tabular-nums; }
</style>
