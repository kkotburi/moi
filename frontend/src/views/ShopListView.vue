<script setup>
import { onMounted, reactive, ref, watch } from 'vue'
import { fetchShopFilters, fetchShops } from '@/api/prices'
import Pagination from '@/components/Pagination.vue'
import EmptyState from '@/components/EmptyState.vue'
import DataSource from '@/components/DataSource.vue'
import { won } from '@/utils/format'
import PageHeader from '@/components/PageHeader.vue'
import LoadState from '@/components/LoadState.vue'
import { useLoader } from '@/composables/useLoader'

const SAVED_KEY = 'moi-shop-sido'
const options = ref({ sido: [], sigungu: [], business_type: [] })
const filters = reactive({
  sido: JSON.parse(localStorage.getItem(SAVED_KEY) || '["경상북도","대구광역시"]'),
  sigungu: '', business_type: '', restaurant: true, max_price: '', q: '', page: 1,
})
const keyword = ref('')
const data = ref({ results: [], next: null, previous: null, count: 0 })

async function loadOptions() {
  try { options.value = (await fetchShopFilters(filters.sido.join(','))).data } catch { /* 필터 목록만 비워 둠 */ }
}

const { loading, error, run } = useLoader()

async function load() {
  const params = { page: filters.page }
  if (filters.sido.length) params.sido = filters.sido.join(',')
  if (filters.sigungu) params.sigungu = filters.sigungu
  if (filters.business_type) params.business_type = filters.business_type
  else if (filters.restaurant) params.restaurant = 'true'
  if (filters.max_price) params.max_price = filters.max_price
  if (filters.q) params.q = filters.q
  const res = await run(() => fetchShops(params))
  if (res) data.value = res.data
}

function toggleSido(sido) {
  const i = filters.sido.indexOf(sido)
  if (i >= 0) filters.sido.splice(i, 1)
  else filters.sido.push(sido)
}

function search() {
  filters.q = keyword.value.trim()
  filters.page = 1
}

onMounted(loadOptions)
watch(() => [...filters.sido], (value) => {
  localStorage.setItem(SAVED_KEY, JSON.stringify(value))
  filters.sigungu = ''
  loadOptions()
})
watch(() => [filters.sido.length, filters.sigungu, filters.business_type, filters.restaurant, filters.max_price], () => { filters.page = 1 })
watch(() => JSON.stringify(filters), load, { immediate: true })
</script>

<template>
  <PageHeader title="착한가격 식당·가게" icon="bi-shop" subtitle="정부와 지자체가 지정한 저렴한 가게예요. 가격은 대표 메뉴(1번 메뉴) 기준으로 걸러요." />

  <div class="card mb-3"><div class="card-body">
    <div class="mb-2 d-flex flex-wrap gap-1">
      <button v-for="s in options.sido" :key="s" class="btn btn-sm"
              :class="filters.sido.includes(s) ? 'btn-success' : 'btn-outline-success'" @click="toggleSido(s)">{{ s }}</button>
      <span v-if="!options.sido.length" class="small text-secondary">지역 데이터가 없어요.</span>
    </div>
    <div class="d-flex flex-wrap gap-2">
      <select v-model="filters.sigungu" class="form-select form-select-sm w-auto">
        <option value="">전체 시·군·구</option>
        <option v-for="s in options.sigungu" :key="s" :value="s">{{ s }}</option>
      </select>
      <select v-model="filters.business_type" class="form-select form-select-sm w-auto">
        <option value="">{{ filters.restaurant ? '식당 전체' : '전체 업종' }}</option>
        <option v-for="t in options.business_type" :key="t" :value="t">{{ t }}</option>
      </select>
      <div class="form-check align-self-center">
        <input id="restaurant" v-model="filters.restaurant" type="checkbox" class="form-check-input" />
        <label for="restaurant" class="form-check-label small">식당만</label>
      </div>
      <div class="input-group input-group-sm w-auto">
        <input v-model.number="filters.max_price" type="number" min="0" step="1000" class="form-control" placeholder="최대 가격" style="width: 110px" />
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
    <EmptyState v-else icon="bi-shop" message="조건에 맞는 가게가 없어요. (데이터가 없다면 착한가격업소 CSV를 넣어 주세요)" />
    <Pagination :page="filters.page" :has-next="!!data.next" :has-prev="!!data.previous" @change="(p) => (filters.page = p)" />
  </LoadState>
  <DataSource :sources="['행정안전부 착한가격업소 현황 (공공데이터포털)']" />
</template>
