<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { fetchShopFilters, fetchShops } from '@/api/prices'
import Pagination from '@/components/Pagination.vue'
import EmptyState from '@/components/EmptyState.vue'
import DataSource from '@/components/DataSource.vue'
import { won } from '@/utils/format'
import PageHeader from '@/components/PageHeader.vue'
import LoadState from '@/components/LoadState.vue'
import { useLoader } from '@/composables/useLoader'

const SAVED_KEY = 'moi-shop-sido'

// 시·도는 드롭다운에서 하나만 고름 (12/19 유저테스트). 예전에 칩으로 여러 개 골라 저장한 값은 첫 번째만 씀
function savedSido() {
  try {
    const saved = JSON.parse(localStorage.getItem(SAVED_KEY))
    if (Array.isArray(saved)) return saved[0] || ''
    if (typeof saved === 'string') return saved
  } catch { /* 저장값이 깨졌으면 전체 */ }
  return '' // 처음 열면 전국을 보여 줌
}

const options = ref({ sido: [], sigungu: [], business_type: [] })
const filters = reactive({
  sido: savedSido(), // '' = 전체 시·도
  sigungu: '', business_type: '', max_price: '', q: '', page: 1,
})
const keyword = ref('')
const data = ref({ results: [], next: null, previous: null, count: 0 })

async function loadOptions() {
  try { options.value = (await fetchShopFilters(filters.sido)).data } catch { /* 필터 목록만 비워 둠 */ }
}

const { loading, error, run } = useLoader()

async function load() {
  const params = { page: filters.page }
  if (filters.sido) params.sido = filters.sido
  if (filters.sigungu) params.sigungu = filters.sigungu
  if (filters.business_type) params.business_type = filters.business_type
  if (filters.max_price) params.max_price = filters.max_price
  if (filters.q) params.q = filters.q
  const res = await run(() => fetchShops(params))
  if (res) data.value = res.data
}

// 지금 고른 조건을 들고 같은 메뉴끼리 비교하는 화면으로 (전국·전체 업종은 거기서 고름)
const nearbyLink = computed(() => {
  const { sido, sigungu, business_type } = filters
  const picked = Object.entries({ sido, sigungu, business_type }).filter(([, value]) => value)
  return { name: 'nearby', query: { tab: 'shop', ...Object.fromEntries(picked) } }
})

function search() {
  filters.q = keyword.value.trim()
  filters.page = 1
}

onMounted(loadOptions)
watch(() => filters.sido, (value) => {
  localStorage.setItem(SAVED_KEY, JSON.stringify(value))
  filters.sigungu = ''
  loadOptions()
})
watch(() => [filters.sido, filters.sigungu, filters.business_type, filters.max_price], () => { filters.page = 1 })
watch(() => JSON.stringify(filters), load, { immediate: true })
</script>

<template>
  <PageHeader title="착한가격 가게" icon="bi-shop" subtitle="정부와 지자체가 지정한 저렴한 가게예요.">
    <RouterLink :to="nearbyLink" class="btn btn-sm btn-outline-secondary" data-test="nearby"><i class="bi bi-geo-alt me-1"></i>같은 메뉴 가격 비교</RouterLink>
  </PageHeader>

  <div class="card mb-3"><div class="card-body">
    <div class="d-flex flex-wrap gap-2">
      <select v-model="filters.sido" class="form-select form-select-sm w-auto" aria-label="시·도" data-test="sido">
        <option value="">전체 시·도</option>
        <option v-for="s in options.sido" :key="s" :value="s">{{ s }}</option>
      </select>
      <select v-model="filters.sigungu" class="form-select form-select-sm w-auto">
        <option value="">전체 시·군·구</option>
        <option v-for="s in options.sigungu" :key="s" :value="s">{{ s }}</option>
      </select>
      <select v-model="filters.business_type" class="form-select form-select-sm w-auto" aria-label="업종" data-test="business-type">
        <option value="">전체 업종</option>
        <option v-for="t in options.business_type" :key="t" :value="t">{{ t }}</option>
      </select>
      <div class="input-group input-group-sm w-auto">
        <span class="input-group-text">대표 메뉴 가격</span>
        <input v-model.number="filters.max_price" type="number" min="0" step="1000" class="form-control" placeholder="예: 8000" aria-label="대표 메뉴 가격의 최대 금액" style="width: 100px" />
        <span class="input-group-text">원 이하</span>
      </div>
      <form class="d-flex gap-2" @submit.prevent="search">
        <input v-model="keyword" class="form-control form-control-sm" placeholder="가게·메뉴 검색" />
        <button class="btn btn-sm btn-outline-secondary text-nowrap">검색</button>
      </form>
    </div>
  </div></div>

  <p class="small text-secondary">{{ data.count }}곳</p>
  <LoadState :loading="loading" :error="error" @retry="load">
    <div v-if="data.results.length" class="row g-3">
      <div v-for="shop in data.results" :key="shop.id" class="col-md-6">
        <div class="card h-100"><div class="card-body">
          <div class="d-flex justify-content-between">
            <h6 class="fw-bold mb-1">{{ shop.name }}</h6>
            <span class="badge text-bg-light">{{ shop.business_group }}</span>
          </div>
          <p class="small text-secondary mb-2">{{ shop.address }}</p>
          <ul class="list-unstyled small mb-0">
            <li v-for="m in shop.menus" :key="m.order" class="d-flex justify-content-between">
              <span>{{ m.name }} <span v-if="m.order === 1" class="badge text-bg-success">대표</span></span>
              <span>{{ won(m.price) }}</span>
            </li>
          </ul>
        </div></div>
      </div>
    </div>
    <EmptyState v-else icon="bi-shop" message="조건에 맞는 가게가 없어요. 지역이나 가격 조건을 바꿔 보세요." />
    <Pagination :page="filters.page" :has-next="!!data.next" :has-prev="!!data.previous" @change="(p) => (filters.page = p)" />
  </LoadState>
  <DataSource :sources="['행정안전부 착한가격업소 현황 (공공데이터포털)']" />
</template>
