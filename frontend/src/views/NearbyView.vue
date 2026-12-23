<script setup>
// 주변 절약 판매처 (F1334): 고른 지역이나 내 위치 근처에서 생필품·외식·서비스를 싸게 파는 곳
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { fetchMenuOptions, fetchProducts, fetchProductOffers, fetchShopFilters, fetchShopOffers } from '@/api/prices'
import DataSource from '@/components/DataSource.vue'
import EmptyState from '@/components/EmptyState.vue'
import LoadState from '@/components/LoadState.vue'
import NearbyMap from '@/components/NearbyMap.vue'
import PageHeader from '@/components/PageHeader.vue'
import { useLoader } from '@/composables/useLoader'
import { count, daysBetween, today, won } from '@/utils/format'
import { mapKey } from '@/utils/kakaoMap'
import { saveRegion, savedRegion } from '@/utils/nearbyRegion'

const OLD_PRICE_DAYS = 30
const RADII = [3, 5, 10, 20]
const MODES = [
  { value: 'balanced', label: '가격·거리 함께 보기' },
  { value: 'cheapest', label: '최저가 순' },
  { value: 'nearest', label: '가까운 순' },
]
const route = useRoute()
const router = useRouter()

// 조건은 주소에 남겨 링크로 열거나 뒤로 갈 수 있게 함. 내 위치와 내가 낸 금액은 주소에 남기지 않음 (명세 8절)
const text = (value) => (typeof value === 'string' ? value : '')
let saved = savedRegion() // 주소에 지역이 없을 때만 씀
const cond = computed(() => {
  const q = route.query
  const region = q.sido ? { sido: text(q.sido), sigungu: text(q.sigungu) } : saved
  return {
    ...region, tab: q.tab === 'shop' ? 'shop' : 'product',
    product: text(q.product), business_type: text(q.business_type), q: text(q.q),
  }
})
const isShop = computed(() => cond.value.tab === 'shop')
function change(patch) {
  const next = { ...cond.value, ...patch }
  router.replace({ query: Object.fromEntries(Object.entries(next).filter(([, value]) => value)) })
}

// ---------------------------------------------------------------- 지역·업종 선택지
const options = ref({ sido: [], sigungu: [], business_type: [], has_location: false })
watch(() => cond.value.sido, async (sido) => {
  try {
    const { data } = await fetchShopFilters(sido)
    if (sido === cond.value.sido) options.value = data
  } catch { /* 선택지만 비워 둠 */ }
}, { immediate: true })
const sigunguOptions = computed(() => (cond.value.sido ? options.value.sigungu : []))
watch(() => [cond.value.sido, cond.value.sigungu], ([sido, sigungu]) => {
  if (!sido || !sigungu) return
  saved = { sido, sigungu }
  saveRegion(saved)
}, { immediate: true })

// ---------------------------------------------------------------- 현재 위치
// 버튼을 눌렀을 때만 위치 권한을 묻고, 약 100m 단위로 줄여 이 화면에서만 씀 (주소·저장소에 남기지 않음)
const here = ref(null) // { lat, lng }
const locating = ref(false)
const locationError = ref('')
const radius = ref({ product: 10, shop: 3 })
const mode = ref('balanced')
// 외식·서비스는 업소 좌표가 들어 있을 때만
const canLocate = computed(() => !isShop.value || options.value.has_location)
const byLocation = computed(() => !!here.value && canLocate.value)
const round3 = (value) => Math.round(value * 1000) / 1000

function locate() {
  locationError.value = ''
  if (!navigator.geolocation) {
    locationError.value = '이 브라우저에서는 현재 위치를 쓸 수 없어요. 지역을 골라 주세요.'
    return
  }
  locating.value = true
  navigator.geolocation.getCurrentPosition(({ coords }) => {
    locating.value = false
    const lat = round3(coords.latitude)
    const lng = round3(coords.longitude)
    if (lat < 33 || lat > 39 || lng < 124 || lng > 132) locationError.value = '국내에서만 쓸 수 있어요. 지역을 골라 주세요.'
    else here.value = { lat, lng }
  }, (e) => {
    locating.value = false
    locationError.value = e.code === 1
      ? '위치 권한이 꺼져 있어요. 브라우저에서 허용하거나 지역을 골라 주세요.'
      : '현재 위치를 찾지 못했어요. 다시 누르거나 지역을 골라 주세요.'
  }, { timeout: 10000, maximumAge: 60000 })
}

const place = computed(() => {
  if (byLocation.value) return { ...here.value, radius_km: radius.value[cond.value.tab] }
  const { sido, sigungu } = cond.value
  return sido && sigungu ? { sido, sigungu } : null
})
const placeName = computed(() => (byLocation.value ? `내 위치 ${place.value.radius_km}km 안` : cond.value.sigungu))

// ---------------------------------------------------------------- 상품 찾기
const productKeyword = ref('')
const products = ref(null) // null = 아직 검색 안 함
const productLoader = useLoader('상품을 찾지 못했어요.')
async function searchProducts() {
  const search = productKeyword.value.trim()
  if (!search) return
  const res = await productLoader.run(() => fetchProducts({ search }))
  products.value = res ? res.data.results : products.value
}
function pickProduct(product) {
  products.value = null
  change({ product: String(product.id) })
}

// ---------------------------------------------------------------- 메뉴 고르기
const menuKeyword = ref('')
const menus = ref([])
watch(() => cond.value.q, (q) => { menuKeyword.value = q }, { immediate: true })
const menuKey = computed(() => {
  const type = cond.value.business_type
  return isShop.value && place.value && type ? JSON.stringify({ ...place.value, business_type: type }) : ''
})
watch(menuKey, async (key) => {
  menus.value = []
  if (!key) return
  try {
    const { data } = await fetchMenuOptions(JSON.parse(key))
    if (key === menuKey.value) menus.value = data
  } catch { /* 선택지 없이 직접 입력할 수 있음 */ }
}, { immediate: true })

// ---------------------------------------------------------------- 결과
const myPrice = ref('') // 숫자가 아니거나 비었으면 조건에서 뺌
const params = computed(() => {
  const { product, business_type: type, q } = cond.value
  if (!place.value || !(isShop.value ? type && q : product)) return null
  const target = isShop.value ? { business_type: type, q } : { product }
  return { ...place.value, ...(byLocation.value && { mode: mode.value }), ...target, ...(myPrice.value > 0 && { my_price: myPrice.value }) }
})
const data = ref(null)
const { loading, error, run } = useLoader()
async function load() {
  if (!params.value) { data.value = null; return }
  const key = JSON.stringify(params.value)
  const res = await run(() => (isShop.value ? fetchShopOffers : fetchProductOffers)(params.value))
  if (res && key === JSON.stringify(params.value)) data.value = res.data
}
watch(isShop, () => { data.value = null; myPrice.value = '' }) // 상품에 낸 금액을 메뉴에 쓰지 않게
watch(() => JSON.stringify(params.value), load, { immediate: true })

const guide = computed(() => {
  if (!place.value) return canLocate.value ? '현재 위치를 쓰거나 시·도와 시·군·구를 골라 주세요.' : '시·도와 시·군·구를 골라 주세요.'
  if (!isShop.value) return '가격을 비교할 상품을 검색해서 골라 주세요.'
  return cond.value.business_type ? '비교할 메뉴를 고르거나 입력해 주세요.' : '업종을 골라 주세요.'
})
const isOld = computed(() => !!data.value?.surveyed_on && daysBetween(data.value.surveyed_on, today()) - 1 > OLD_PRICE_DAYS)
const emptyMessage = computed(() => {
  if (byLocation.value) return `${placeName.value}에서 찾지 못했어요. 반경을 넓히거나 지역으로 찾아 보세요.`
  if (isShop.value && menus.value.length) return '이 메뉴를 파는 착한가격업소가 없어요. 위의 메뉴에서 골라 보세요.'
  return '이 지역에는 가격이 있는 곳이 없어요.'
})
const widerRadius = computed(() => (byLocation.value ? RADII.find((r) => r > place.value.radius_km) : undefined))

// 지도의 핀과 목록을 서로 이어 줌
const selected = ref(null)
const mapFailed = ref(false) // 지도를 못 불러왔으면 '지도에서 보기'를 숨김
const hasSpot = (place) => place.latitude != null && place.longitude != null
const showMap = computed(() => !!mapKey() && !!data.value?.results.some(hasSpot))
watch(data, () => { selected.value = null })
watch(showMap, (shown) => { if (shown) mapFailed.value = false })
async function selectFromMap(id) {
  selected.value = id
  await nextTick()
  document.getElementById(`nearby-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}
const mapPane = ref(null)
function showOnMap(id) {
  selected.value = id
  mapPane.value?.$el.scrollIntoView({ behavior: 'smooth', block: 'nearest' }) // 휴대폰에서는 지도가 목록 위에 있어 화면 밖일 수 있음
}
const onlyPriceBlocked = computed(() => data.value?.count === 0 && data.value.excluded_by_price > 0)
</script>

<template>
  <PageHeader title="내 주변 싼 곳" subtitle="고른 지역이나 내 위치 근처에서 같은 상품·메뉴를 싸게 파는 곳을 찾아요." />

  <ul class="nav nav-pills mb-3">
    <li class="nav-item"><button class="nav-link" :class="{ active: !isShop }" :aria-pressed="!isShop" data-test="tab-product" @click="change({ tab: '' })">생필품</button></li>
    <li class="nav-item"><button class="nav-link" :class="{ active: isShop }" :aria-pressed="isShop" data-test="tab-shop" @click="change({ tab: 'shop' })">외식·서비스</button></li>
  </ul>

  <div class="card mb-3"><div class="card-body search-card">
    <div class="steps">
      <div class="step" role="group" aria-labelledby="step-where">
        <div id="step-where" class="step-label"><span>1</span>어디서</div>
        <div class="d-flex flex-wrap gap-2">
          <template v-if="byLocation">
            <button type="button" class="btn btn-sm btn-outline-secondary" data-test="use-region" @click="here = null"><i class="bi bi-map me-1"></i>지역으로 찾기</button>
            <select v-model.number="radius[cond.tab]" class="form-select form-select-sm w-auto" aria-label="반경" data-test="radius">
              <option v-for="r in RADII" :key="r" :value="r">{{ r }}km 안</option>
            </select>
          </template>
          <button v-else-if="canLocate" type="button" class="btn btn-sm btn-outline-secondary" :disabled="locating" data-test="locate" @click="locate">
            <i class="bi bi-crosshair me-1"></i>{{ locating ? '찾는 중' : '현재 위치' }}
          </button>
          <select v-if="!byLocation" :value="cond.sido" class="form-select form-select-sm w-auto" aria-label="시·도" data-test="sido"
                  @change="change({ sido: $event.target.value, sigungu: '' })">
            <option value="" disabled>시·도</option>
            <option v-for="s in options.sido" :key="s" :value="s">{{ s }}</option>
          </select>
          <select v-if="!byLocation" :value="cond.sigungu" class="form-select form-select-sm w-auto" aria-label="시·군·구" data-test="sigungu"
                  :disabled="!cond.sido" @change="change({ sigungu: $event.target.value })">
            <option value="" disabled>시·군·구</option>
            <option v-for="s in sigunguOptions" :key="s" :value="s">{{ s }}</option>
          </select>
        </div>
        <p v-if="locationError && canLocate" class="small text-danger step-more mb-0" role="alert" data-test="location-error">{{ locationError }}</p>
      </div>

      <div class="step" role="group" aria-labelledby="step-what">
        <div id="step-what" class="step-label"><span>2</span>무엇을</div>
        <div class="d-flex flex-wrap gap-2">
          <select v-if="isShop" :value="cond.business_type" class="form-select form-select-sm w-auto" aria-label="업종" data-test="business-type"
                  @change="change({ business_type: $event.target.value, q: '' })">
            <option value="" disabled>업종</option>
            <option v-for="t in options.business_type" :key="t" :value="t">{{ t }}</option>
          </select>
          <form v-if="isShop" id="nearby-search" @submit.prevent="change({ q: menuKeyword.trim() })">
            <input v-model="menuKeyword" class="form-control form-control-sm" maxlength="50" placeholder="메뉴 (예: 김치찌개)" aria-label="메뉴" data-test="menu" />
          </form>
          <form v-else id="nearby-search" @submit.prevent="searchProducts">
            <input v-model="productKeyword" class="form-control form-control-sm" placeholder="상품 검색 (예: 라면)" aria-label="상품" data-test="product" />
          </form>
        </div>
        <div class="step-more">
          <div v-if="isShop && menus.length" data-test="menu-options">
            <p class="small text-secondary mb-2">{{ placeName }}에서 고를 수 있는 메뉴</p>
            <div class="d-flex flex-wrap gap-2">
              <button v-for="m in menus" :key="m.name" type="button" class="btn btn-sm" :class="m.name === cond.q ? 'btn-moi' : 'btn-outline-secondary'"
                      @click="change({ q: m.name })">{{ m.name }} <span class="small">{{ count(m.shop_count) }}곳</span></button>
            </div>
          </div>
          <template v-if="!isShop">
            <p v-if="productLoader.error.value" class="small text-danger mb-0">{{ productLoader.error.value }}</p>
            <p v-else-if="products && !products.length" class="small text-secondary mb-0">찾는 상품이 없어요. 다른 말로 검색해 보세요.</p>
            <div v-else-if="products" class="list-group product-list" data-test="products">
              <button v-for="p in products" :key="p.id" type="button" class="list-group-item list-group-item-action" @click="pickProduct(p)">
                {{ p.name }} <span class="small text-secondary">{{ p.kind_name }}</span>
              </button>
            </div>
          </template>
        </div>
      </div>

      <div class="step" role="group" aria-labelledby="step-option">
        <div id="step-option" class="step-label"><span>3</span>더 고르기</div>
        <div class="d-flex flex-wrap align-items-center gap-2">
          <div class="input-group input-group-sm w-auto">
            <span class="input-group-text">내가 산 가격</span>
            <input v-model.lazy.number="myPrice" type="number" min="1" step="1" class="form-control my-price" aria-label="내가 산 가격 (안 써도 돼요)" aria-describedby="my-price-hint" data-test="my-price" />
            <span class="input-group-text">원</span>
          </div>
          <select v-if="byLocation" v-model="mode" class="form-select form-select-sm w-auto" aria-label="정렬" data-test="mode">
            <option v-for="m in MODES" :key="m.value" :value="m.value">{{ m.label }}</option>
          </select>
          <span id="my-price-hint" class="small text-secondary">안 써도 돼요. 산 가격을 쓰면 더 싼 곳만 보여 줘요.</span>
        </div>
      </div>
    </div>
    <!-- 입력칸의 form 과 이어져 있어 Enter 로도 검색됨 -->
    <div class="search-side">
      <button type="submit" form="nearby-search" class="btn btn-moi search-button" data-test="search"><i class="bi bi-search me-2"></i>검색</button>
    </div>
  </div></div>

  <p v-if="!params" class="text-secondary" data-test="guide">{{ guide }}</p>
  <LoadState v-else :loading="loading" :error="error" @retry="load">
    <template v-if="data">
      <h6 class="fw-bold mb-1">{{ isShop ? cond.q : data.query.product_name }}</h6>
      <p class="small text-secondary">
        {{ placeName }} {{ count(data.count) }}곳<template v-if="data.count > data.results.length"> 중 {{ data.results.length }}곳</template>
        <template v-if="data.surveyed_on"> · {{ data.surveyed_on }} 조사</template>
        <template v-if="data.base_date"> · {{ data.base_date }} 기준</template>
        <span v-if="isOld" class="badge text-bg-warning ms-1" data-test="old">오래된 가격</span>
      </p>

      <!-- 넓은 화면: 지도는 왼쪽에 고정, 목록은 오른쪽. 좁은 화면이나 지도가 없을 때는 위에서 아래로 -->
      <div :class="{ 'map-layout': showMap && !mapFailed }">
        <NearbyMap v-if="showMap" ref="mapPane" class="map-pane" :center="byLocation ? here : null" :places="data.results" :selected="selected" @select="selectFromMap" @fail="mapFailed = true" />

        <div>
          <ol v-if="data.results.length" class="list-unstyled d-grid gap-2">
            <li v-for="r in data.results" :id="`nearby-${r.id}`" :key="r.id" class="card" :class="{ 'border-primary': r.id === selected }" data-test="result"><div class="card-body d-flex justify-content-between gap-3">
              <div>
                <div class="fw-bold">{{ r.name }} <span class="badge text-bg-light">{{ r.store_type_display || r.business_group }}</span></div>
                <div v-if="r.menu_name" class="small">{{ r.menu_name }}</div>
                <div class="small text-secondary">
                  <template v-if="r.distance_km !== null">{{ r.distance_km.toFixed(1) }}km · </template>{{ r.address }}
                  <button v-if="showMap && !mapFailed && hasSpot(r)" type="button" class="btn btn-link btn-sm p-0 align-baseline" @click="showOnMap(r.id)">지도에서 보기</button>
                </div>
                <div class="small text-moi">{{ r.reason }}</div>
              </div>
              <div class="text-end text-nowrap">
                <div class="fw-bold">{{ won(r.price) }}</div>
                <div v-if="r.saving" class="small text-positive">{{ won(r.saving) }} 절약</div>
                <span v-if="r.is_sale" class="badge text-bg-success">할인</span>
                <span v-if="r.is_plus_one" class="badge text-bg-success ms-1">1+1</span>
              </div>
            </div></li>
          </ol>
          <EmptyState v-else-if="onlyPriceBlocked" icon="bi-check-circle" message="내가 산 가격보다 싼 곳이 없어요.">
            <button class="btn btn-sm btn-outline-secondary" data-test="clear-price" @click="myPrice = ''">산 가격 빼고 보기</button>
          </EmptyState>
          <EmptyState v-else icon="bi-shop" :message="emptyMessage" />

          <p v-if="data.count + data.excluded_by_price < 3" class="small text-secondary mt-3 mb-0" data-test="few">
            비교할 곳이 적어요. <template v-if="!byLocation">가까운 다른 시·군·구도 골라 보세요.</template>
            <button v-if="widerRadius" type="button" class="btn btn-sm btn-outline-secondary" data-test="wider" @click="radius[cond.tab] = widerRadius">{{ widerRadius }}km로 넓히기</button>
            <template v-if="!isShop"> 생필품은 참가격이 조사한 매장만 나와요.</template>
          </p>
          <p v-if="data.excluded_no_location" class="small text-secondary mt-3 mb-0" data-test="no-location">
            위치 정보가 없는 전국 {{ data.excluded_no_location.toLocaleString('ko-KR') }}곳은 거리를 알 수 없어 뺐어요. 지역으로 찾으면 함께 나와요.
          </p>
          <p class="small text-secondary mt-3 mb-0">{{ data.notice }}<template v-if="byLocation"> 거리는 직선거리예요. 내 위치는 저장하지 않아요.</template></p>
        </div>
      </div>
    </template>
  </LoadState>
  <DataSource :sources="[isShop ? '행정안전부 착한가격업소 현황 (공공데이터포털)' : '한국소비자원 참가격']" />
</template>

<style scoped>
.my-price { width: 90px; }
.search-card { display: flex; gap: 1.25rem; }
.search-side { display: flex; align-items: center; padding-left: 1.25rem; border-left: 1px solid var(--bs-border-color); }
.search-button { min-width: 7.5rem; padding: 1rem 1.25rem; font-weight: 600; white-space: nowrap; }
.steps { display: grid; gap: 1rem; flex: 1; min-width: 0; align-content: start; }
.step { display: grid; grid-template-columns: 5.5rem minmax(0, 1fr); gap: 0.5rem; align-items: start; }
.step-label { font-weight: 600; font-size: 0.875rem; line-height: 2rem; white-space: nowrap; }
.step-label span {
  display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 20px; margin-right: 0.25rem;
  border-radius: 50%; background: var(--moi-primary); color: #fff; font-size: 0.75rem;
}
.step-more { grid-column: 2; }
.step-more:empty { display: none; }
@media (max-width: 575.98px) { /* 휴대폰: 지도가 너무 아래로 밀리지 않게 줄이고, 메뉴·상품 목록은 넓게 */
  .search-card { flex-direction: column; gap: 1rem; }
  .search-side { padding-left: 0; border-left: 0; }
  .search-button { width: 100%; padding: 0.5rem; }
  .steps { gap: 0.5rem; }
  .step { grid-template-columns: 4.7rem minmax(0, 1fr); gap: 0.25rem; }
  .step-label { font-size: 0.8125rem; }
  .step-label span { width: 17px; height: 17px; margin-right: 0.25rem; }
  .step-more { grid-column: 1 / -1; }
}
.product-list { max-height: 280px; overflow-y: auto; }
.map-pane { scroll-margin-top: 80px; } /* 위쪽 메뉴에 가리지 않게 */
@media (min-width: 992px) {
  .map-layout { display: grid; grid-template-columns: minmax(0, 3fr) minmax(0, 2fr); gap: 1.25rem; align-items: start; }
  .map-pane { position: sticky; top: 80px; } /* 목록을 내려도 지도가 보이게 */
}
</style>
