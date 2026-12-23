<script setup>
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { fetchProduct } from '@/api/prices'
import LoadState from '@/components/LoadState.vue'
import DataSource from '@/components/DataSource.vue'
import PriceLineChart from '@/components/PriceLineChart.vue'
import { won } from '@/utils/format'
import { loadErrorMessage } from '@/utils/error'
import { useLoader } from '@/composables/useLoader'

const route = useRoute()
const data = ref(null)
const { error, missing, run } = useLoader((e) => loadErrorMessage(e, '상품')) // 상품을 빠르게 바꿔 눌러도 마지막 상품의 응답만 반영

// 더 싼 상품을 누르면 같은 화면에서 주소만 바뀌므로 id 가 바뀔 때마다 다시 읽음
async function load() {
  const { id } = route.params
  if (!id) return
  const res = await run(() => fetchProduct(id))
  if (res) data.value = res.data
}
watch(() => route.params.id, load, { immediate: true })

const unitLabel = (product) => (product.unit === 'ea' ? '1개당' : `100${product.unit}당`)
</script>

<template>
  <RouterLink to="/products" class="back-link"><i class="bi bi-arrow-left"></i>생필품 시세</RouterLink>
  <p v-if="missing" class="text-secondary">{{ error }}</p>
  <LoadState v-else-if="error" :error="error" @retry="load" />
  <div v-else-if="data">
    <div class="card mb-4"><div class="card-body">
      <div class="d-flex align-items-center gap-3">
        <span class="stat-icon flex-shrink-0"><i class="bi bi-basket"></i></span>
        <div>
          <span class="badge text-bg-light">{{ data.product.kind_name }}</span>
          <h4 class="page-title mt-1 mb-0">{{ data.product.name }}</h4>
        </div>
      </div>
      <p class="small text-secondary mt-2 mb-0">
        <template v-if="data.product.volume">용량 {{ data.product.volume }}{{ data.product.unit_display }}</template>
        <template v-if="data.product.maker"> · {{ data.product.maker }}</template>
      </p>
      <RouterLink :to="{ name: 'nearby', query: { product: data.product.id } }" class="btn btn-sm btn-outline-secondary mt-3" data-test="nearby">
        <i class="bi bi-geo-alt me-1"></i>우리 지역에서 싼 매장 찾기
      </RouterLink>
    </div></div>

    <div class="row g-4">
      <div class="col-lg-7">
        <div class="card mb-4"><div class="card-body">
          <h6 class="fw-bold">매장 종류별 가격 <span class="small text-secondary fw-normal">{{ data.surveyed_on }} 조사</span></h6>
          <div v-if="data.prices.length" class="table-responsive">
            <table class="price-table table table-sm align-middle mb-0">
              <thead><tr><th>매장</th><th class="text-end">최저</th><th class="text-end" title="조사한 가격을 순서대로 놓았을 때 가운데 값">보통</th><th class="text-end">최고</th><th class="text-end">할인 최저</th><th class="text-end">매장 수</th></tr></thead>
              <tbody>
                <tr v-for="row in data.prices" :key="row.store_type">
                  <td>{{ row.store_type_display }}</td>
                  <td class="text-end">{{ won(row.min_price) }}</td>
                  <td class="text-end fw-semibold">{{ won(row.median_price) }}</td>
                  <td class="text-end">{{ won(row.max_price) }}</td>
                  <td class="text-end">{{ row.sale_min_price ? won(row.sale_min_price) : '-' }}</td>
                  <td class="text-end">{{ row.store_count }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p v-else class="small text-secondary mb-0">가격 기록이 없어요.</p>
        </div></div>

        <div class="card"><div class="card-body">
          <h6 class="fw-bold">조사일별 가격 <span class="small text-secondary fw-normal">가장 싼 매장 종류의 보통 가격</span></h6>
          <PriceLineChart :points="data.history" />
          <p v-if="!data.history.length" class="small text-secondary mb-0">기록이 없어요.</p>
        </div></div>
      </div>

      <div class="col-lg-5">
        <div class="card border-success"><div class="card-body">
          <h6 class="fw-bold">더 싼 비슷한 상품</h6>
          <p v-if="data.alternatives.base" class="small text-secondary">
            이 상품: {{ won(data.alternatives.base.price) }} · {{ unitLabel(data.product) }} {{ won(data.alternatives.base.unit_price) }}
          </p>
          <RouterLink v-for="alt in data.alternatives.items" :key="alt.product.id"
                      :to="{ name: 'product', params: { id: alt.product.id } }"
                      class="d-block border rounded p-2 mb-2 text-decoration-none text-reset">
            <div class="fw-semibold">{{ alt.product.name }}</div>
            <div class="small">{{ won(alt.price) }} · {{ unitLabel(alt.product) }} <span class="text-moi fw-semibold">{{ won(alt.unit_price) }}</span></div>
          </RouterLink>
          <p v-if="!data.alternatives.items.length" class="small text-secondary mb-0">같은 조사일에 더 저렴한 비슷한 상품이 없어요.</p>
          <p class="small text-secondary mt-2 mb-0">같은 품목·단위, 용량 0.5~2배인 상품을 같은 조사일 가격으로 비교해요.</p>
        </div></div>
      </div>
    </div>
    <DataSource :sources="['한국소비자원 참가격']" />
  </div>
</template>

<style scoped>
.price-table td { white-space: nowrap; }
/* 휴대폰에서 금액과 "원"이 두 줄로 나뉘지 않도록 글자와 칸 간격을 줄이고, 제목만 띄어쓰기에서 줄을 바꿈 */
@media (max-width: 575.98px) {
  .price-table { font-size: 0.75rem; }
  .price-table th, .price-table td { padding-left: 0.25rem; padding-right: 0.25rem; }
  .price-table th { word-break: keep-all; }
}
</style>
