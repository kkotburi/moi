<script setup>
import { computed, onMounted, ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import { fetchChallenges, fetchRecommendations } from '@/api/challenges'
import { fetchSummary } from '@/api/ledger'
import ChallengeCard from '@/components/ChallengeCard.vue'
import TypeCharacter from '@/components/TypeCharacter.vue'
import { percent, rough, withObject, won } from '@/utils/format'
import { isReducible } from '@/utils/categories'
import LoadState from '@/components/LoadState.vue'
import { useLoader } from '@/composables/useLoader'
import coast from '@/assets/home/coast.webp'
import coastSmall from '@/assets/home/coast-small.webp'
import market from '@/assets/home/market.webp'

const auth = useAuthStore()
const popular = ref([])
const recommended = ref([])
const summary = ref(null)
const ongoingCount = ref(0) // 참여한 챌린지 중 지금 진행 중인 것
const joinedPath = computed(() => (auth.user
  ? { name: 'profile', params: { username: auth.user.username } }
  : { name: 'challenges', query: { joined: 'true' } })) // 내 정보를 아직 못 불러왔을 때

const INFO = [
  { to: '/products', icon: 'bi-basket', title: '생필품 시세', desc: '매장 종류별 가격을 비교하고 더 싼 상품을 찾아요.' },
  { to: '/shops', icon: 'bi-shop', title: '착한가격 가게', desc: '정부가 지정한 저렴한 가게를 찾아요.' },
  { to: '/nearby', icon: 'bi-geo-alt', title: '내 주변 싼 곳', desc: '같은 상품과 메뉴를 싸게 파는 곳을 비교해요.' },
]

// 로그인 전에 보여 주는 예시 리포트
const EXAMPLE = {
  total: 1284500, impulse_amount: 372500, days: 30, count: 1,
  by_category: [['외식', 0.38], ['생필품', 0.24], ['교통', 0.12], ['카페·간식', 0.1], ['문화·여가', 0.08]]
    .map(([name, ratio]) => ({ category: name, name, ratio, amount: 1284500 * ratio })),
}
const report = computed(() => (auth.isLoggedIn ? summary.value : EXAMPLE))
const bars = computed(() => (report.value?.by_category || []).slice(0, 5)) // 많이 쓴 순
const barHeight = (row) => `${Math.max((row.amount / bars.value[0].amount) * 100, 4)}%`

// 줄여 보자고 할 카테고리: 내가 정한 고정비만 빼고 가장 많이 쓴 곳 (생필품도 줄이기로 통일: 12/20 결정)
const topCategory = computed(() => (auth.isLoggedIn
  ? summary.value?.by_category?.find((c) => isReducible(c.code, auth.user))
  : EXAMPLE.by_category[0]))
const saving = computed(() => (topCategory.value ? rough((topCategory.value.amount * 0.2 * 30) / report.value.days) : 0))
const impulseRate = computed(() => (report.value?.total ? report.value.impulse_amount / report.value.total : 0))

const { loading, error, run } = useLoader()

async function loadPopular() {
  const res = await run(() => fetchChallenges({ ordering: 'popular', recruiting: 'true' }))
  if (res) popular.value = res.data.results.slice(0, 3)
}

async function countOngoing() {
  let count = 0
  for (let page = 1, more = true; more; page += 1) {
    const { data } = await fetchChallenges({ joined: 'true', page })
    count += data.results.filter((c) => c.status === 'ongoing').length
    more = !!data.next
  }
  return count
}

async function loadMine() {
  if (!auth.isLoggedIn) return
  try {
    const [rec, sum, ongoing] = await Promise.all([
      fetchRecommendations(3), fetchSummary(), countOngoing(),
    ])
    recommended.value = rec.data
    summary.value = sum.data
    ongoingCount.value = ongoing
  } catch {
    // 내 요약을 못 불러오면 그 칸만 비워 둠 (아래 인기 챌린지 칸에서 연결 오류를 보여 줌)
  }
}

onMounted(() => Promise.all([loadPopular(), loadMine()]))
</script>

<template>
  <div class="home">
    <section class="kv">
      <img :src="coast" :srcset="`${coastSmall} 1080w, ${coast} 1920w`" sizes="100vw" alt="" fetchpriority="high" />
      <div class="wrap kv-in">
        <h1>내 소비를 숫자로 보고,<br />함께 아끼는 습관을 만들어요</h1>
        <p>실제 물가 데이터로 아낄 수 있는 금액을 알려드려요.</p>
        <div class="kv-act">
          <RouterLink :to="auth.isLoggedIn ? '/ledger' : '/signup'" class="btn btn-moi btn-lg">{{ auth.isLoggedIn ? '가계부 쓰기' : '무료로 시작하기' }}</RouterLink>
          <RouterLink v-if="auth.isLoggedIn" to="/challenges/plan" class="more light">얼마나 아낄지 계산하기<i class="bi bi-arrow-right"></i></RouterLink>
          <RouterLink v-else to="/mbti/quiz" class="more light" data-test="guest-quiz">소비 MBTI 해 보기<i class="bi bi-arrow-right"></i></RouterLink>
        </div>
      </div>
    </section>

    <section class="band">
      <div class="wrap">
        <div class="head">
          <h2 v-if="auth.isLoggedIn && summary?.count">이번 달에는<br />{{ won(summary.total) }}을 썼어요</h2>
          <h2 v-else-if="auth.isLoggedIn">이번 달 지출</h2>
          <h2 v-else>한 달 지출을<br />이렇게 한눈에 보여드려요</h2>
          <RouterLink to="/analysis" class="more">소비 분석 보기<i class="bi bi-arrow-right"></i></RouterLink>
        </div>
        <div class="report">
          <div class="chart">
            <div class="chart-head"><strong>많이 쓴 곳</strong><span>{{ auth.isLoggedIn ? '이번 달 기준' : '예시 금액' }}</span></div>
            <div v-if="bars.length" class="bars">
              <div v-for="(row, i) in bars" :key="row.category" class="col-bar">
                <div class="area"><span class="tag" :class="{ on: i === 0 }">{{ percent(row.ratio) }}</span><div class="fill" :class="{ on: i === 0 }" :style="{ height: barHeight(row) }"></div></div>
                <span class="name">{{ row.name }}</span>
              </div>
            </div>
            <p v-else-if="summary" class="text-secondary py-4 mb-0">아직 이번 달 기록이 없어요. <RouterLink to="/ledger">첫 지출 기록하기</RouterLink></p>
          </div>
          <div class="stats">
            <div v-if="topCategory"><span>{{ withObject(topCategory.name) }} 20% 줄이면 30일에 약</span><strong>{{ won(saving) }}</strong></div>
            <div><span>충동 소비 비율</span><strong>{{ percent(impulseRate) }}</strong></div>
            <!-- 내 프로필의 '참여한 챌린지' 목록으로 (프로필의 첫 탭) -->
            <RouterLink v-if="auth.isLoggedIn" :to="joinedPath" data-test="joined-link"><span>진행 중인 챌린지</span><strong>{{ ongoingCount }}개</strong></RouterLink>
            <div v-else><span>한 달 지출 (예시)</span><strong>{{ won(EXAMPLE.total) }}</strong></div>
          </div>
        </div>
      </div>
    </section>

    <section class="sec wrap">
      <div class="head"><h2>기록하고, 비교하고,<br />줄일 곳을 찾아요</h2></div>
      <div class="tiles">
        <RouterLink to="/ledger" class="tile photo"><img :src="market" alt="" loading="lazy" /><h3>가계부</h3><p>지출을 기록하고 계획 소비와 충동 소비를 나눠 봐요.</p><i class="bi bi-arrow-right go"></i></RouterLink>
        <RouterLink to="/analysis" class="tile aqua"><h3>소비 분석</h3><p>같은 가구원 수 평균과 비교하고 나만의 물가상승률을 확인해요.</p><i class="bi bi-arrow-right go"></i></RouterLink>
        <RouterLink to="/challenges/plan" class="tile dark"><h3>시뮬레이션</h3><p>규칙을 정하면 1년 절약액을 계산해요.</p><i class="bi bi-arrow-right go"></i></RouterLink>
        <RouterLink to="/mbti" class="tile gray"><h3>소비 MBTI</h3><p>{{ auth.user?.spending_type ? `나는 ${auth.user.spending_type.name}` : '8가지 캐릭터로 소비 성향을 알아봐요.' }}</p><TypeCharacter class="owl" :code="auth.user?.spending_type?.code || 'PVX'" name="" :size="92" /></RouterLink>
      </div>
    </section>

    <section v-if="auth.isLoggedIn && recommended.length" class="sec wrap">
      <div class="head">
        <h2 data-test="recommended">나에게 맞는 추천 챌린지</h2>
        <span class="text-secondary">최근 30일 소비 기록과 소비 MBTI 기준</span>
      </div>
      <div class="row g-4">
        <div v-for="c in recommended" :key="c.id" class="col-md-4"><ChallengeCard :challenge="c" /></div>
      </div>
    </section>

    <section class="sec wrap last">
      <div class="head">
        <h2>지금 인기 있는 챌린지</h2>
        <RouterLink to="/challenges" class="more">전체 보기<i class="bi bi-arrow-right"></i></RouterLink>
      </div>
      <LoadState :loading="loading" :error="error" @retry="loadPopular">
        <div v-if="popular.length" class="row g-4">
          <div v-for="c in popular" :key="c.id" class="col-md-4"><ChallengeCard :challenge="c" /></div>
        </div>
        <p v-else class="text-secondary mb-0">
          지금 참여할 수 있는 챌린지가 없어요. <RouterLink to="/challenges/new" class="fw-semibold">첫 챌린지를 만들어 보세요</RouterLink>
        </p>
      </LoadState>
    </section>

    <section class="info">
      <div class="wrap">
        <RouterLink v-for="f in INFO" :key="f.to" :to="f.to"><i class="bi" :class="f.icon"></i><strong>{{ f.title }}</strong><span>{{ f.desc }}</span></RouterLink>
        <p class="credit">사진: <a href="https://commons.wikimedia.org/wiki/File:Aerial_View,_A_coastline_of_Hailing_Island,_Yangjiang_City.jpg">YikyuenG</a>, <a href="https://commons.wikimedia.org/wiki/File:Matin_ensoleill%C3%A9_au_march%C3%A9_de_la_Terrasse.jpg">Touam (Hervé Agnoux)</a> (<a href="https://creativecommons.org/licenses/by-sa/4.0/deed.ko">CC BY-SA 4.0</a>, Wikimedia Commons), 크기를 줄여 씀</p>
      </div>
    </section>
  </div>
</template>

<style scoped>
.wrap { width: 100%; max-width: 1400px; margin-inline: auto; padding-inline: clamp(20px, 3.4vw, 48px); }
.kv { position: relative; height: 100svh; min-height: 560px; max-height: 960px; margin-top: calc(var(--moi-nav-height) * -1); display: flex; align-items: flex-end; overflow: hidden; background: #0f3d42; }
.kv > img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.kv::after { content: ''; position: absolute; inset: 0; background: linear-gradient(180deg, rgb(8 32 36 / 0.5) 0%, rgb(8 32 36 / 0.05) 28%, rgb(8 32 36 / 0.25) 50%, rgb(8 32 36 / 0.86) 100%); }
.kv-in { position: relative; z-index: 1; padding-bottom: clamp(96px, 12vh, 128px); color: #fff; }
.kv h1 { color: #fff; font-size: clamp(1.8rem, 5vw, 4.5rem); font-weight: 600; line-height: 1.25; letter-spacing: -0.03em; margin: 0 0 1.1rem; }
.kv p { font-size: clamp(1rem, 1.4vw, 1.25rem); margin: 0 0 1.9rem; }
.kv-act { display: flex; flex-wrap: wrap; align-items: center; gap: 1.1rem 1.75rem; }
.more { display: inline-flex; align-items: center; gap: 0.7rem; font-size: 0.95rem; font-weight: 600; color: var(--moi-navy) !important; text-decoration: none; white-space: nowrap; }
.more i { width: 38px; height: 38px; border-radius: 50%; display: grid; place-items: center; background: #fff; color: var(--moi-primary); border: 1px solid #dfe6e6; transition: background-color 0.15s, color 0.15s; }
.more:hover i { background: var(--moi-aqua); color: var(--moi-navy); }
.more.light { color: #fff !important; }
.more.light i { border-color: #fff; }
h2 { font-size: clamp(1.65rem, 3.4vw, 3rem) !important; font-weight: 600; line-height: 1.3; letter-spacing: -0.025em; color: var(--moi-navy); margin: 0; }
.head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: 1.25rem; margin-bottom: clamp(1.75rem, 3.5vw, 3rem); }
.sec { padding-top: clamp(72px, 9vw, 132px); }
.last { padding-bottom: clamp(72px, 9vw, 132px); }
.band { padding-block: clamp(72px, 8vw, 120px); background: linear-gradient(180deg, #fff 0%, #fff 34%, #dff2f3 100%); }
.report { display: grid; grid-template-columns: minmax(0, 1.7fr) minmax(0, 1fr); gap: 24px; }
.chart { border-top: 2px solid var(--moi-navy); background: #fff; padding: 1.4rem 1.5rem 1.1rem; }
.chart-head { display: flex; justify-content: space-between; color: var(--moi-navy); }
.chart-head span { color: var(--moi-text-sub); font-size: 0.85rem; }
.bars { display: flex; margin-top: 1rem; }
.col-bar { flex: 1 1 0; min-width: 0; text-align: center; }
.area { height: 250px; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; border-bottom: 1px solid #e3e3e3; }
.fill { width: 100%; background: linear-gradient(180deg, #e6e9e9, #fff); }
.fill.on { background: linear-gradient(180deg, var(--moi-aqua), #e9f6f7); }
.tag { font-size: 0.85rem; font-weight: 600; color: var(--moi-text-sub); margin-bottom: 8px; padding: 4px 9px; font-variant-numeric: tabular-nums; }
.tag.on { background: var(--moi-aqua); color: var(--moi-navy); border-radius: var(--moi-radius); }
.name { display: block; padding-top: 0.7rem; font-size: 0.85rem; color: var(--moi-text-sub); }
.stats { display: grid; gap: 12px; }
.stats > * { background: rgb(255 255 255 / 0.85); border-radius: var(--moi-radius); padding: 1.25rem 1.5rem; display: flex; flex-direction: column; justify-content: center; gap: 0.2rem; }
.stats > a { text-decoration: none; }
.stats > a:hover { background: #fff; }
.stats span { color: var(--moi-text-sub); font-size: 0.9rem; }
.stats strong { font-size: clamp(1.6rem, 2.5vw, 2.4rem); font-weight: 600; letter-spacing: -0.03em; color: var(--moi-navy); font-variant-numeric: tabular-nums; line-height: 1.3; }
.tiles { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); grid-template-rows: repeat(2, 178px); gap: 20px; }
.tile { position: relative; overflow: hidden; border-radius: var(--moi-radius); padding: 1.75rem 2rem; color: #fff !important; text-decoration: none; }
.tile h3 { font-size: 1.45rem; font-weight: 600; margin: 0 0 0.35rem; color: inherit; position: relative; }
.tile p { margin: 0; font-size: 0.98rem; max-width: 19em; position: relative; line-height: 1.5; }
.photo, .aqua { grid-row: span 2; }
.photo img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.photo::before { content: ''; position: absolute; inset: 0; z-index: 0; background: linear-gradient(180deg, rgb(8 32 36 / 0.82), rgb(8 32 36 / 0.35) 60%, rgb(8 32 36 / 0.3)); }
.photo { z-index: 0; }
.photo img { z-index: -1; }
.aqua { background: var(--moi-aqua); color: var(--moi-navy) !important; }
.dark { background: var(--moi-text); }
.gray { background: var(--moi-primary); }
.gray p { max-width: 11em; }
.go { position: absolute; right: 1.5rem; bottom: 1.5rem; width: 42px; height: 42px; border-radius: 50%; display: grid; place-items: center; background: #fff; color: var(--moi-primary); font-size: 1.1rem; }
.owl { position: absolute; right: 1.25rem; bottom: 1.1rem; }
.info { background: var(--moi-well); padding-block: clamp(48px, 5vw, 72px) 28px; }
.info .wrap { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 20px; }
.info a:not(.credit a) { background: #fff; border-radius: var(--moi-radius); padding: 2.1rem 1.5rem; text-align: center; text-decoration: none; color: var(--moi-navy); display: flex; flex-direction: column; align-items: center; gap: 0.3rem; }
.info i { font-size: 2.1rem; color: var(--moi-primary); line-height: 1; margin-bottom: 0.7rem; }
.info strong { font-size: 1.1rem; font-weight: 600; }
.info span { color: var(--moi-text-sub); font-size: 0.93rem; }
.credit { grid-column: 1 / -1; margin: 0.6rem 0 0; font-size: 0.78rem; color: var(--moi-text-sub); }
.credit a { color: var(--moi-text-sub) !important; }
@media (max-width: 991px) {
  .report { grid-template-columns: minmax(0, 1fr); }
  .tiles { grid-template-columns: repeat(2, minmax(0, 1fr)); grid-template-rows: 280px 178px; }
  .photo, .aqua { grid-row: auto; }
}
@media (max-width: 575px) {
  .tiles, .info .wrap { grid-template-columns: minmax(0, 1fr); }
  .tiles { grid-template-rows: 240px; grid-auto-rows: 170px; }
  .area { height: 180px; }
  .chart { padding-inline: 0.5rem; }
  .name, .tag { font-size: 0.75rem; }
}
</style>
