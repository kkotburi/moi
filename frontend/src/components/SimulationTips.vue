<script setup>
// 시뮬레이션 결과 아래: 이 목표를 지키는 데 쓸 만한 가게와 상품 (착한가격업소·참가격)
// 여기서 실패해도 위의 계산 결과에는 영향을 주지 않습니다.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { fetchSavingTips, fetchShopFilters } from '@/api/prices'
import { useLoader } from '@/composables/useLoader'
import { nearbyQueryOf } from '@/utils/categories'
import { count, won } from '@/utils/format'
import { saveRegion, savedRegion } from '@/utils/nearbyRegion'

const props = defineProps({
  category: { type: Object, required: true }, // { code, name }
  price: { type: Number, required: true }, // 이 금액 이하인 메뉴를 찾음
  isTarget: Boolean, // price 가 정한 목표인지, 평소 결제 1건 평균인지
})
const DELAY = 400

const region = ref(savedRegion())
const options = ref({ sido: [], sigungu: [] })
const tips = ref(null)
const { loading, error, run } = useLoader('절약 방법을 불러오지 못했어요.')

const shops = computed(() => tips.value?.shops)
const products = computed(() => tips.value?.products)
const visible = computed(() => !!(shops.value || products.value?.items.length || error.value))
const nearbyLink = computed(() => ({ name: 'nearby', query: { ...nearbyQueryOf(props.category.code), ...region.value } }))
const priceText = computed(() => (props.isTarget ? `목표인 ${won(shops.value.max_price)}` : `평소 1건 평균인 ${won(shops.value.max_price)}`))

async function load() {
  clearTimeout(timer)
  const { sido, sigungu } = region.value
  const params = { category: props.category.code, my_price: props.price }
  if (sido && sigungu) Object.assign(params, { sido, sigungu })
  const res = await run(() => fetchSavingTips(params))
  if (res) tips.value = res.data
}

// 슬라이더를 움직이는 동안에는 기다렸다가 한 번만
let timer = null
watch(() => props.price, () => {
  clearTimeout(timer)
  timer = setTimeout(load, DELAY)
})
watch(() => props.category.code, () => {
  tips.value = null // 앞 카테고리의 가게가 남아 보이지 않게
  load()
}, { immediate: true })
onBeforeUnmount(() => clearTimeout(timer))

async function loadRegions(sido) {
  try {
    const { data } = await fetchShopFilters(sido)
    if (sido === region.value.sido) options.value = data
  } catch { /* 선택지만 비워 둠 */ }
}
watch(() => !!shops.value, (shown) => { if (shown) loadRegions(region.value.sido) })

function changeSido(sido) {
  region.value = { sido, sigungu: '' }
  options.value = { ...options.value, sigungu: [] }
  loadRegions(sido)
  load()
}
function changeSigungu(sigungu) {
  region.value = { ...region.value, sigungu }
  if (sigungu) saveRegion(region.value)
  load()
}
</script>

<template>
  <section v-if="visible" class="card mt-3" aria-label="실제로 아낄 수 있는 방법" data-test="tips"><div class="card-body">
    <h6 class="fw-bold mb-1">실제로 이렇게 아낄 수 있어요</h6>
    <p v-if="error" class="small text-danger mb-0" role="alert">
      {{ error }} <button type="button" class="btn btn-link btn-sm p-0 align-baseline" data-test="tips-retry" @click="load">다시 불러오기</button>
    </p>

    <div v-if="tips" :class="{ loading }" :aria-busy="loading">
      <div v-if="shops" class="mt-3" data-test="tip-shops">
        <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-2">
          <div class="fw-semibold">저렴한 {{ category.name }} 가게</div>
          <div class="d-flex gap-2">
            <select class="form-select form-select-sm w-auto" aria-label="시·도" :value="region.sido" data-test="tip-sido" @change="changeSido($event.target.value)">
              <option value="">시·도</option>
              <option v-for="s in options.sido" :key="s" :value="s">{{ s }}</option>
            </select>
            <select class="form-select form-select-sm w-auto" aria-label="시·군·구" :value="region.sigungu" :disabled="!region.sido" data-test="tip-sigungu" @change="changeSigungu($event.target.value)">
              <option value="">시·군·구</option>
              <option v-for="s in options.sigungu" :key="s" :value="s">{{ s }}</option>
            </select>
          </div>
        </div>
        <p v-if="shops.need_region" class="small text-secondary mb-0" data-test="tip-need-region">지역을 고르면 {{ priceText }} 이하 메뉴가 있는 착한가격업소를 보여 줘요.</p>
        <p v-else-if="!shops.count" class="small text-secondary mb-0" data-test="tip-no-shop">
          <template v-if="shops.total">이 지역 착한가격업소 {{ shops.total }}곳에는 대표 메뉴가 {{ priceText }} 이하인 곳이 없어요.</template>
          <template v-else>이 지역에는 등록된 {{ category.name }} 착한가격업소가 없어요. 가까운 다른 지역을 골라 보세요.</template>
        </p>
        <template v-else>
          <p class="small text-secondary mb-2">대표 메뉴가 {{ priceText }} 이하인 곳 {{ count(shops.count) }}곳<template v-if="shops.count > shops.items.length"> 중 {{ shops.items.length }}곳</template></p>
          <ul class="tips list-unstyled mb-0">
            <li v-for="s in shops.items" :key="s.shop_id">
              <div class="d-flex justify-content-between gap-2"><span class="fw-semibold">{{ s.menu_name }}</span><strong class="text-nowrap">{{ won(s.price) }}</strong></div>
              <div class="small">{{ s.name }}</div>
              <div class="small text-secondary">{{ s.address }}</div>
            </li>
          </ul>
          <div class="d-flex flex-wrap justify-content-between gap-2 mt-2 small">
            <span class="text-secondary">{{ shops.source }} · {{ shops.base_date }} 기준. 지금 가격과 다를 수 있어요.</span>
            <RouterLink :to="nearbyLink" data-test="tip-nearby">같은 메뉴끼리 비교하기</RouterLink>
          </div>
        </template>
      </div>

      <div v-if="products?.items.length" class="mt-3" data-test="tip-products">
        <div class="fw-semibold">{{ products.purpose === 'home' ? '집에서 먹는다면' : '단위가격이 싼 상품' }}</div>
        <p class="small text-secondary mb-2">
          <template v-if="products.purpose === 'home'">대신 살 만한 상품의 가격이에요. 한 끼·한 잔에 드는 돈은 먹는 양에 따라 달라서 위 계산에는 넣지 않았어요.</template>
          <template v-else>가계부에는 어떤 상품을 샀는지가 없어서, 자주 사는 품목에서 양에 비해 싼 상품을 골랐어요.</template>
        </p>
        <ul class="tips list-unstyled mb-0">
          <li v-for="p in products.items" :key="p.product_id">
            <div class="small text-secondary">{{ p.kind }}</div>
            <div class="d-flex justify-content-between gap-2">
              <RouterLink :to="{ name: 'product', params: { id: p.product_id } }" class="fw-semibold">{{ p.name }}</RouterLink>
              <strong class="text-nowrap">{{ won(p.price) }}</strong>
            </div>
            <div class="small">{{ p.unit_label }}당 {{ won(Math.round(p.unit_price)) }} <span class="text-secondary">· {{ p.store_type_display }}</span></div>
            <div class="small text-secondary">같은 품목 {{ p.compared }}개의 중간값 {{ won(Math.round(p.typical_unit_price)) }}보다 {{ Math.round(p.diff_rate * 100) }}% 싸요</div>
          </li>
        </ul>
        <p class="small text-secondary mt-2 mb-0">{{ products.source }} · {{ products.surveyed_on }} 조사한 매장들의 중간 가격이에요. 품질과 종류는 비교하지 않았어요.</p>
      </div>
    </div>
  </div></section>
</template>

<style scoped>
.loading { opacity: .5; }
.tips { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 280px), 1fr)); gap: .5rem; }
.tips li { border: 1px solid var(--moi-border); border-radius: .5rem; padding: 0.75rem; min-width: 0; overflow-wrap: anywhere; }
</style>
