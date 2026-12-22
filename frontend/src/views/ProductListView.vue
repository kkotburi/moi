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
  <PageHeader title="생필품 시세" icon="bi-basket" subtitle="대형마트·슈퍼·편의점·백화점에서 조사한 실제 판매 가격이에요. 상품을 누르면 매장 종류별 가격과 더 싼 상품을 볼 수 있어요." />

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
    <div v-if="data.results.length" class="list-group">
      <RouterLink v-for="p in data.results" :key="p.id" :to="{ name: 'product', params: { id: p.id } }"
                  class="list-group-item list-group-item-action d-flex justify-content-between align-items-center">
        <div>
          <div class="fw-semibold">{{ p.name }}</div>
          <div class="small text-secondary">{{ p.kind_name }}<template v-if="p.volume"> · {{ p.volume }}{{ p.unit_display }}</template></div>
        </div>
        <div v-if="p.latest" class="text-end">
          <div class="fw-bold">{{ won(p.latest.price) }}</div>
          <div class="small text-secondary" title="그날 가장 싼 매장 종류의 보통 가격">가장 싼 매장 기준 · {{ p.latest.surveyed_on }} 조사</div>
        </div>
      </RouterLink>
    </div>
    <EmptyState v-else icon="bi-basket"
                :message="filters.search || filters.kind ? '조건에 맞는 상품이 없어요. 다른 이름이나 품목으로 찾아보세요.' : '상품 데이터가 아직 없어요.'" />
    <Pagination :page="filters.page" :has-next="!!data.next" :has-prev="!!data.previous" @change="(p) => (filters.page = p)" />
  </LoadState>
  <DataSource :sources="['한국소비자원 참가격']" />
</template>
