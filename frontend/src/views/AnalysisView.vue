<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { fetchBenchmark, fetchInflation, fetchSummary } from '@/api/ledger'
import PeriodPicker from '@/components/PeriodPicker.vue'
import CategoryBars from '@/components/CategoryBars.vue'
import DataSource from '@/components/DataSource.vue'
import { firstDayOfMonth, percent, today, won } from '@/utils/format'
import { isFixedCost } from '@/utils/categories'
import PageHeader from '@/components/PageHeader.vue'
import LoadState from '@/components/LoadState.vue'
import { useLoader } from '@/composables/useLoader'

const auth = useAuthStore()
// 기본 기간은 '이번 달' (가계부·홈과 같게, 12/19 회의 12번)
const period = reactive({ start: firstDayOfMonth(), end: today() })
const summary = ref(null)
const bench = ref(null)
const infl = ref(null)
const SIZE = { 1: '1인', 2: '2인', 3: '3인' }

const { loading, error, run } = useLoader()

async function load() {
  const params = { start: period.start, end: period.end }
  const res = await run(() => Promise.all([fetchSummary(params), fetchBenchmark(params), fetchInflation(params)]))
  if (!res) return
  const [s, b, i] = res
  summary.value = s.data
  bench.value = b.data
  infl.value = i.data
}

// 소수 첫째 자리까지 항상 표시 (+2.1% 와 +2% 가 섞이지 않게)
const signedPercent = (rate) => `${rate > 0 ? '+' : ''}${(Math.round(rate * 1000) / 10).toFixed(1)}%`
// 줄여 볼 만한 카테고리: 내가 정한 고정비와 생필품은 습관으로 줄이기 어려우므로 빼고 많이 쓴 순서로 3개 (홈 리포트와 같은 기준)
const reducible = computed(() => (summary.value?.by_category || []).filter((c) => !isFixedCost(c.code, auth.user) && c.code !== 'groceries').slice(0, 3))
// 나의 물가상승률을 한 문장으로 (12/19 유저테스트 분석 2): '1년 전 1만 원어치가 지금은 약 n원'
const inflationSentence = computed(() => {
  const my = infl.value?.my_rate
  if (my === null || my === undefined) return ''
  const pct = `${(Math.round(Math.abs(my) * 1000) / 10).toFixed(1)}%`
  const move = my > 0 ? `${pct} 올랐어요` : my < 0 ? `${pct} 내렸어요` : '그대로예요'
  const now = Math.round((10000 * (1 + my)) / 10) * 10
  let sentence = `내가 돈을 쓰는 곳 기준으로, 물가가 1년 전보다 ${move}. 1년 전에 1만 원이던 소비가 지금은 약 ${won(now)}이에요.`
  const overall = infl.value.overall_rate
  if (overall !== null && overall !== undefined) {
    const diff = Math.round((my - overall) * 1000) / 10
    sentence += diff > 0 ? ' 전체 물가보다 더 많이 올랐어요.' : diff < 0 ? ' 전체 물가보다 덜 올랐어요.' : ' 전체 물가와 비슷해요.'
  }
  return sentence
})
// 생필품은 줄이기보다 같은 물건을 싸게 사도록 가격 비교로 안내 (12/19 회의 15번)
const groceries = computed(() => (summary.value?.by_category || []).find((c) => c.code === 'groceries' && c.amount > 0))
// 평균보다 많이 쓰면 빨강, 적게 쓰면 초록, 같으면 회색
const diffClass = (rate) => (rate > 0 ? 'text-negative' : rate < 0 ? 'text-positive' : 'text-secondary')
const barWidth = (group) => `${(group.my_monthly / Math.max(group.my_monthly, group.average, 1)) * 100}%`
const avgWidth = (group) => `${(group.average / Math.max(group.my_monthly, group.average, 1)) * 100}%`

watch(() => [period.start, period.end], load, { immediate: true })
</script>

<template>
  <PageHeader title="소비 분석" icon="bi-pie-chart" subtitle="같은 가구원 수 평균과 비교하고, 내 소비 기준의 물가상승률을 확인해요" />
  <div class="mb-3"><PeriodPicker v-model:start="period.start" v-model:end="period.end" /></div>

  <LoadState :loading="loading" :error="error" @retry="load">
    <div class="row g-4">
      <div class="col-lg-4">
        <div class="card h-100"><div class="card-body">
          <h6 class="fw-bold">기간 요약</h6>
          <template v-if="summary">
            <div class="stat-value">{{ won(summary.total) }}</div>
            <p class="small text-secondary">{{ summary.days }}일 · 기록 {{ summary.count }}건 · 충동 {{ won(summary.impulse_amount) }}</p>
            <CategoryBars :rows="summary.by_category" />
            <div v-if="reducible.length" class="reduce mt-3" data-test="reduce">
              <div class="small fw-semibold mb-2">어디를 줄여 볼까요?</div>
              <div class="d-flex flex-wrap gap-2">
                <RouterLink v-for="c in reducible" :key="c.category" :to="{ name: 'challenge-plan', query: { category: c.category } }"
                            class="btn btn-sm btn-outline-success">{{ c.name }} 줄여보기 <i class="bi bi-arrow-right"></i></RouterLink>
              </div>
            </div>
            <div v-if="groceries" class="reduce mt-2" data-test="groceries-tip">
              <div class="small fw-semibold mb-2">{{ groceries.name }}은 줄이기보다 싸게 사기</div>
              <RouterLink to="/products" class="btn btn-sm btn-outline-secondary">
                <i class="bi bi-basket me-1"></i>생필품 가격 비교하기 <i class="bi bi-arrow-right"></i>
              </RouterLink>
            </div>
          </template>
        </div></div>
      </div>

      <div class="col-lg-4">
        <div class="card h-100"><div class="card-body">
          <h6 class="fw-bold">또래 가구와 비교</h6>
          <template v-if="bench?.available">
            <p class="small text-secondary">
              {{ SIZE[bench.household_size] }} 가구 월평균 ({{ bench.year }}년) vs 내 지출 (30일 환산)
              <RouterLink v-if="auth.user" :to="{ name: 'settings', query: { next: '/analysis' } }" class="ms-1">가구원 수 바꾸기</RouterLink>
            </p>
            <div v-for="g in bench.groups" :key="g.key" class="mb-3">
              <div class="d-flex justify-content-between small">
                <span>{{ g.label }}</span>
                <span :class="diffClass(g.diff_rate)">{{ signedPercent(g.diff_rate) }}</span>
              </div>
              <div class="progress mb-1" style="height: 7px"><div class="progress-bar bg-success" :style="{ width: barWidth(g) }"></div></div>
              <div class="progress" style="height: 7px"><div class="progress-bar bg-secondary" :style="{ width: avgWidth(g) }"></div></div>
              <div class="d-flex justify-content-between small text-secondary"><span>나 {{ won(g.my_monthly) }}</span><span>평균 {{ won(g.average) }}</span></div>
            </div>
            <p v-if="bench.excluded_categories.length" class="small text-secondary mb-0">
              통계 항목과 맞지 않아 뺀 카테고리: {{ bench.excluded_categories.join(', ') }}
            </p>
            <DataSource :sources="[`국가데이터처 KOSIS 가계동향조사 (${bench.source})`]" />
          </template>
          <p v-else class="small text-secondary">{{ bench?.message }}</p>
        </div></div>
      </div>

      <div class="col-lg-4">
        <div class="card h-100"><div class="card-body">
          <h6 class="fw-bold">나의 물가상승률</h6>
          <template v-if="infl?.available">
            <p class="small text-secondary">{{ infl.base_month }} 기준, 1년 전 같은 달과 비교</p>
            <p v-if="inflationSentence" class="infl-sentence" data-test="inflation-sentence">{{ inflationSentence }}</p>
            <div class="row text-center mb-3">
              <div class="col"><div class="small text-secondary">전체 물가</div><div class="fs-4 fw-bold">{{ infl.overall_rate === null ? '-' : signedPercent(infl.overall_rate) }}</div></div>
              <div class="col"><div class="small text-secondary">내 물가</div><div class="fs-4 fw-bold text-moi">{{ infl.my_rate === null ? '-' : signedPercent(infl.my_rate) }}</div></div>
            </div>
            <ul class="list-group list-group-flush small">
              <li v-for="g in infl.groups" :key="g.key" class="list-group-item d-flex justify-content-between px-0">
                <span>{{ g.label }} <span v-if="g.weight !== undefined" class="text-secondary">(내 지출 {{ percent(g.weight) }})</span></span>
                <span>{{ signedPercent(g.rate) }}</span>
              </li>
            </ul>
            <p v-if="infl.my_rate === null" class="small text-secondary mt-2 mb-0">기간에 기록이 없어 전체 물가만 보여 줘요.</p>
            <DataSource :sources="['한국은행 경제통계시스템(ECOS) 소비자물가지수']" />
          </template>
          <p v-else class="small text-secondary">{{ infl?.message }}</p>
        </div></div>
      </div>
    </div>
  </LoadState>
</template>

<style scoped>
.infl-sentence { background: var(--moi-primary-soft); border-radius: 10px; padding: 0.6rem 0.8rem; font-size: 0.9rem; }
</style>
