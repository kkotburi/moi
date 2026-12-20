<script setup>
import { computed, onMounted, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { fetchChallenges, fetchRecommendations } from '@/api/challenges'
import { fetchSummary } from '@/api/ledger'
import ChallengeCard from '@/components/ChallengeCard.vue'
import TypeCharacter from '@/components/TypeCharacter.vue'
import { percent, withObject, won } from '@/utils/format'
import { isFixedCost } from '@/utils/categories'
import LoadState from '@/components/LoadState.vue'
import { useLoader } from '@/composables/useLoader'

const auth = useAuthStore()
const popular = ref([])
const recommended = ref([])
const summary = ref(null)
const joinedCount = ref(0)

const FEATURES = [
  { to: '/ledger', icon: 'bi-journal-text', title: '가계부', desc: '기간을 정해 지출을 기록하고 계획·충동 소비를 나눠 봐요.' },
  { to: '/analysis', icon: 'bi-pie-chart', title: '소비 분석', desc: '같은 가구원 수 평균과 비교하고 나만의 물가상승률을 확인해요.' },
  { to: '/challenges/plan', icon: 'bi-calculator', title: '시뮬레이션', desc: '카테고리와 규칙을 정하면 1년 절약액을 계산하고 바로 챌린지로 만들어요.' },
  { to: '/mbti', icon: 'bi-person-badge', title: '소비 MBTI', desc: '가계부를 AI가 분석하거나 간이 검사로 성향을 알아봐요.' },
  { to: '/products', icon: 'bi-basket', title: '생필품 가격', desc: '마트·편의점·시장 가격을 비교하고 더 싼 상품을 찾아요.' },
  { to: '/shops', icon: 'bi-shop', title: '착한가격 식당', desc: '정부가 지정한 저렴한 가게를 지역과 가격으로 찾아요.' },
]

// 줄여 보자고 할 카테고리: 내가 정한 고정비와 생필품은 습관으로 줄이기 어려우므로 빼고 가장 많이 쓴 곳
const topCategory = computed(() => summary.value?.by_category?.find((c) => !isFixedCost(c.code, auth.user) && c.code !== 'groceries'))
// 생필품은 줄이기 대신 더 싼 가격으로 안내 (12/19 회의 15번)
const groceries = computed(() => summary.value?.by_category?.find((c) => c.code === 'groceries' && c.amount > 0))
const impulseRate = computed(() => (summary.value?.total ? summary.value.impulse_amount / summary.value.total : 0))

const { loading, error, run } = useLoader()

async function loadPopular() {
  const res = await run(() => fetchChallenges({ ordering: 'popular', recruiting: 'true' }))
  if (res) popular.value = res.data.results.slice(0, 3)
}

async function loadMine() {
  if (!auth.isLoggedIn) return
  try {
    const [rec, sum, joined] = await Promise.all([
      fetchRecommendations(3), fetchSummary(), fetchChallenges({ joined: 'true' }),
    ])
    recommended.value = rec.data
    summary.value = sum.data
    joinedCount.value = joined.data.count
  } catch {
    // 내 요약을 못 불러오면 그 칸만 비워 둠 (아래 인기 챌린지 칸에서 연결 오류를 보여 줌)
  }
}

onMounted(() => Promise.all([loadPopular(), loadMine()]))
</script>

<template>
  <!-- 히어로 -->
  <section class="hero mb-4">
    <div class="row align-items-center g-4">
      <div class="col-lg-7">
        <span class="hero-eyebrow"><i class="bi bi-shield-check me-1"></i>공공데이터 기반 절약 리포트</span>
        <h1 class="hero-title">내 소비를 숫자로 보고,<br />함께 아끼는 습관을 만들어요</h1>
        <p class="hero-desc">가계부로 소비 MBTI를 확인하고, 실제 물가·가격 데이터로 아낄 수 있는 금액을 계산한 뒤 챌린지 모임에서 함께 실천하세요.</p>
        <div class="d-flex flex-wrap gap-2">
          <RouterLink :to="auth.isLoggedIn ? '/ledger' : '/signup'" class="btn btn-light btn-lg fw-bold text-primary px-4">
            {{ auth.isLoggedIn ? '가계부 쓰기' : '무료로 시작하기' }}
          </RouterLink>
          <RouterLink v-if="!auth.isLoggedIn" to="/mbti/quiz" class="btn btn-outline-light btn-lg px-4" data-test="guest-quiz">소비 MBTI 해 보기</RouterLink>
          <RouterLink to="/challenges/plan" class="btn btn-outline-light btn-lg px-4">시뮬레이션</RouterLink>
        </div>
      </div>
      <div class="col-lg-5">
        <div class="report-card">
          <div class="d-flex justify-content-between align-items-center mb-3">
            <span class="small text-secondary">{{ auth.isLoggedIn ? '이번 달 지출' : '이번 달 지출 (예시)' }}</span>
            <span class="badge badge-primary-soft">{{ auth.isLoggedIn ? '내 리포트' : '미리보기' }}</span>
          </div>
          <template v-if="auth.isLoggedIn">
            <div class="stat-value mb-3">{{ won(summary?.total) }}</div>
            <div v-for="row in summary?.by_category?.slice(0, 3) || []" :key="row.category" class="mb-2">
              <div class="d-flex justify-content-between small"><span>{{ row.name }}</span><span>{{ percent(row.ratio) }}</span></div>
              <div class="progress" style="height: 6px"><div class="progress-bar" :style="{ width: percent(row.ratio), background: row.color }"></div></div>
            </div>
            <p v-if="!summary?.count" class="small text-secondary mb-0">아직 이번 달 기록이 없어요.</p>
          </template>
          <template v-else>
            <div class="stat-value mb-3">1,284,500원</div>
            <div v-for="row in [{ n: '외식', r: 38, c: '#ff8a65' }, { n: '생필품', r: 24, c: '#81c784' }, { n: '교통', r: 12, c: '#4fc3f7' }]" :key="row.n" class="mb-2">
              <div class="d-flex justify-content-between small"><span>{{ row.n }}</span><span>{{ row.r }}%</span></div>
              <div class="progress" style="height: 6px"><div class="progress-bar" :style="{ width: `${row.r}%`, background: row.c }"></div></div>
            </div>
          </template>
          <div class="saving-tip mt-3">
            <i class="bi bi-graph-down-arrow"></i>
            <span v-if="auth.isLoggedIn && topCategory">{{ withObject(topCategory.name) }} 20% 줄이면 30일 기준 약 <strong>{{ won(Math.round(topCategory.amount * 0.2 * 30 / summary.days)) }}</strong> 절약</span>
            <span v-else><span class="badge text-bg-light me-1">예시</span>외식을 20% 줄이면 1년에 약 <strong>1,170,000원</strong> 절약</span>
          </div>
          <RouterLink v-if="auth.isLoggedIn && groceries" to="/products" class="saving-tip groceries-tip mt-2" data-test="groceries-tip">
            <i class="bi bi-basket"></i>
            <span>{{ groceries.name }} {{ won(groceries.amount) }}, 같은 물건을 더 싸게 살 수 있는지 가격 비교하기 →</span>
          </RouterLink>
        </div>
      </div>
    </div>
  </section>

  <!-- 내 요약 -->
  <section v-if="auth.isLoggedIn" class="row g-3 mb-4">
    <div class="col-md-3 col-6">
      <div class="card h-100"><div class="card-body">
        <span class="stat-icon mb-2"><i class="bi bi-wallet2"></i></span>
        <div class="stat-label">이번 달 지출</div>
        <div class="fs-5 fw-bold">{{ won(summary?.total) }}</div>
      </div></div>
    </div>
    <div class="col-md-3 col-6">
      <div class="card h-100"><div class="card-body">
        <span class="stat-icon warning mb-2"><i class="bi bi-lightning-charge"></i></span>
        <div class="stat-label">충동 소비 비율</div>
        <div class="fs-5 fw-bold">{{ percent(impulseRate) }}</div>
      </div></div>
    </div>
    <div class="col-md-3 col-6">
      <div class="card h-100"><div class="card-body">
        <span class="stat-icon mb-2"><i class="bi bi-person-badge"></i></span>
        <div class="stat-label">나의 소비 MBTI</div>
        <RouterLink v-if="auth.user?.spending_type" to="/mbti" class="d-flex align-items-center gap-2 text-reset text-decoration-none">
          <TypeCharacter :code="auth.user.spending_type.code" :name="auth.user.spending_type.name" :size="40" />
          <span><span class="d-block fw-bold lh-sm">{{ auth.user.spending_type.name }}</span><span class="small text-secondary">{{ auth.user.spending_type.code }}</span></span>
        </RouterLink>
        <RouterLink v-else to="/mbti" class="fw-bold">확인하기 →</RouterLink>
      </div></div>
    </div>
    <div class="col-md-3 col-6">
      <!-- 참여 중인 챌린지 목록 → 상세로 (12/19 회의) -->
      <RouterLink :to="{ name: 'challenges', query: { joined: 'true' } }" class="card h-100 card-link-hover text-reset text-decoration-none" data-test="joined-link">
        <div class="card-body">
          <span class="stat-icon positive mb-2"><i class="bi bi-flag"></i></span>
          <div class="stat-label">참여 중인 챌린지</div>
          <div class="fs-5 fw-bold">{{ joinedCount }}개</div>
          <span class="small fw-bold text-moi">목록 보기 →</span>
        </div>
      </RouterLink>
    </div>
  </section>

  <!-- 기능 -->
  <section class="mb-5">
    <h5 class="fw-bold mb-3">모이에서 할 수 있는 일</h5>
    <div class="row g-3">
      <div v-for="f in FEATURES" :key="f.to" class="col-md-6 col-lg-4">
        <RouterLink :to="f.to" class="text-decoration-none text-reset">
          <div class="card h-100 card-link-hover"><div class="card-body d-flex gap-3">
            <span class="stat-icon flex-shrink-0"><i class="bi" :class="f.icon"></i></span>
            <div>
              <div class="fw-bold mb-1">{{ f.title }}</div>
              <div class="small text-secondary">{{ f.desc }}</div>
            </div>
          </div></div>
        </RouterLink>
      </div>
    </div>
  </section>

  <section v-if="auth.isLoggedIn && recommended.length" class="mb-5">
    <div class="d-flex flex-wrap align-items-baseline gap-2 mb-3">
      <h5 class="fw-bold mb-0" data-test="recommended">나에게 맞는 추천 챌린지</h5>
      <span class="small text-secondary">최근 30일 소비 기록과 소비 MBTI 기준</span>
    </div>
    <div class="row g-3">
      <div v-for="c in recommended" :key="c.id" class="col-md-4">
        <ChallengeCard :challenge="c" />
        <p v-if="c.reason" class="small text-secondary mt-1 mb-0" data-test="recommend-reason"><i class="bi bi-lightbulb me-1"></i>{{ c.reason }}</p>
      </div>
    </div>
  </section>

  <section>
    <div class="d-flex justify-content-between align-items-center mb-3">
      <h5 class="fw-bold mb-0">지금 인기 있는 챌린지</h5>
      <span class="d-flex gap-3">
        <RouterLink to="/challenges" class="small fw-semibold">전체 보기 <i class="bi bi-chevron-right"></i></RouterLink>
      </span>
    </div>
    <LoadState :loading="loading" :error="error" @retry="loadPopular">
      <div v-if="popular.length" class="row g-3">
        <div v-for="c in popular" :key="c.id" class="col-md-4"><ChallengeCard :challenge="c" /></div>
      </div>
      <div v-else class="card"><div class="card-body text-center text-secondary py-4">
        지금 참여할 수 있는 챌린지가 없어요. <RouterLink to="/challenges/new" class="fw-semibold">첫 챌린지를 만들어 보세요</RouterLink>
      </div></div>
    </LoadState>
  </section>
</template>

<style scoped>
.hero {
  background: radial-gradient(1200px 400px at 90% -10%, rgba(31, 94, 255, 0.55), transparent 60%),
    linear-gradient(135deg, #0b1f3a 0%, #13305c 100%);
  border-radius: 24px;
  padding: 2.5rem 2.25rem;
  color: #fff;
}
.hero-eyebrow {
  display: inline-block; font-size: 0.8rem; font-weight: 600;
  background: rgba(255, 255, 255, 0.12); border-radius: 99px; padding: 0.3rem 0.75rem; margin-bottom: 1rem;
}
.hero-title { color: #fff; font-weight: 800; font-size: clamp(1.7rem, 3.2vw, 2.4rem); line-height: 1.3; }
.hero-desc { color: rgba(255, 255, 255, 0.75); margin: 1rem 0 1.5rem; max-width: 34rem; }
.btn-outline-light { --bs-btn-hover-color: var(--moi-navy); border-color: rgba(255, 255, 255, 0.4); }
.report-card {
  background: #fff; color: var(--moi-text); border-radius: 20px; padding: 1.5rem;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.25);
}
.saving-tip {
  display: flex; gap: 0.6rem; align-items: center; font-size: 0.85rem;
  background: var(--moi-positive-soft); color: #075e43; border-radius: 12px; padding: 0.7rem 0.85rem;
}
.saving-tip i { font-size: 1.1rem; }
.groceries-tip { background: #f5f7fa; color: var(--moi-text); text-decoration: none; }
.groceries-tip:hover { background: #eceff3; }
</style>
