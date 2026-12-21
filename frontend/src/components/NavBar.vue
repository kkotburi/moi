<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import UserAvatar from '@/components/UserAvatar.vue'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const MONEY = [
  { to: '/ledger', icon: 'bi-journal-text', label: '가계부', desc: '기간별 지출 기록' },
  { to: '/analysis', icon: 'bi-pie-chart', label: '소비 분석', desc: '가구 비교 · 나의 물가' },
  { to: '/challenges/plan', icon: 'bi-calculator', label: '시뮬레이션', desc: '규칙 하나로 얼마나 아낄까' },
  { to: '/mbti', icon: 'bi-person-badge', label: '소비 MBTI', desc: '나의 소비 성향' },
]
const SAVING = [
  { to: '/products', icon: 'bi-basket', label: '생필품 시세', desc: '매장 종류별 가격과 변화' },
  { to: '/shops', icon: 'bi-shop', label: '착한가격 가게', desc: '정부가 지정한 저렴한 가게' },
  { to: '/nearby', icon: 'bi-geo-alt', label: '내 주변 싼 곳', desc: '같은 상품·메뉴를 싸게 파는 곳' },
]

const inGroup = (items) => items.some((item) => route.path.startsWith(item.to))
const moneyActive = computed(() => inGroup(MONEY))
const savingActive = computed(() => inGroup(SAVING))

// 휴대폰 메뉴: 메뉴 바깥을 누르거나 다른 화면으로 가면 닫음
const navEl = ref(null)
const togglerEl = ref(null)
const menuEl = ref(null)
function closeMenu() {
  if (menuEl.value?.classList.contains('show')) togglerEl.value.click() // 여닫는 일은 Bootstrap 이 하게 둠
}
const onOutside = (event) => { if (!navEl.value?.contains(event.target)) closeMenu() }
let page = null
onMounted(() => {
  page = document.getElementById('app') || document // iOS 는 document 에 단 click 이 빈 곳에서 오지 않음
  page.addEventListener('click', onOutside)
})
onBeforeUnmount(() => page?.removeEventListener('click', onOutside))
watch(() => route.fullPath, closeMenu)

async function onLogout() {
  await auth.logout()
  router.push({ name: 'home' })
}
</script>

<template>
  <nav ref="navEl" class="navbar navbar-expand-lg moi-nav sticky-top">
    <div class="container">
      <RouterLink class="navbar-brand d-flex align-items-center gap-2" to="/">
        <span class="logo-mark"><i class="bi bi-wallet2"></i></span>
        <span class="brand-text">모이</span>
      </RouterLink>
      <button ref="togglerEl" class="navbar-toggler border-0" type="button" data-bs-toggle="collapse" data-bs-target="#nav"
              aria-controls="nav" aria-expanded="false" aria-label="메뉴 열기·닫기">
        <span class="navbar-toggler-icon"></span>
      </button>
      <div id="nav" ref="menuEl" class="collapse navbar-collapse">
        <ul class="navbar-nav me-auto gap-lg-1">
          <li class="nav-item dropdown hover-dropdown">
            <a class="nav-link dropdown-toggle" :class="{ active: moneyActive }" href="#" data-bs-toggle="dropdown">내 돈 관리</a>
            <ul class="dropdown-menu moi-menu">
              <li v-for="item in MONEY" :key="item.to">
                <RouterLink class="dropdown-item" :to="item.to">
                  <i class="bi" :class="item.icon"></i>
                  <span><strong>{{ item.label }}</strong><small>{{ item.desc }}</small></span>
                </RouterLink>
              </li>
            </ul>
          </li>
          <li class="nav-item dropdown hover-dropdown">
            <a class="nav-link dropdown-toggle" :class="{ active: savingActive }" href="#" data-bs-toggle="dropdown">절약 정보</a>
            <ul class="dropdown-menu moi-menu">
              <li v-for="item in SAVING" :key="item.to">
                <RouterLink class="dropdown-item" :to="item.to">
                  <i class="bi" :class="item.icon"></i>
                  <span><strong>{{ item.label }}</strong><small>{{ item.desc }}</small></span>
                </RouterLink>
              </li>
            </ul>
          </li>
          <li class="nav-item"><RouterLink class="nav-link" to="/challenges">챌린지</RouterLink></li>
        </ul>
        <div class="d-flex align-items-center gap-2">
          <template v-if="auth.isLoggedIn">
            <div class="dropdown hover-dropdown">
              <button class="btn btn-sm user-chip dropdown-toggle" data-bs-toggle="dropdown">
                <UserAvatar :user="auth.user || {}" :size="24" />
                {{ auth.user?.nickname || auth.user?.username }}
              </button>
              <ul class="dropdown-menu dropdown-menu-end">
                <li v-if="auth.user">
                  <RouterLink class="dropdown-item" :to="{ name: 'profile', params: { username: auth.user.username } }">
                    <i class="bi bi-person me-2"></i>내 프로필
                  </RouterLink>
                </li>
                <li><RouterLink class="dropdown-item" to="/settings"><i class="bi bi-gear me-2"></i>설정</RouterLink></li>
                <li><hr class="dropdown-divider" /></li>
                <li><a class="dropdown-item text-danger" href="#" @click.prevent="onLogout"><i class="bi bi-box-arrow-right me-2"></i>로그아웃</a></li>
              </ul>
            </div>
          </template>
          <template v-else>
            <RouterLink class="btn btn-sm btn-outline-secondary" to="/login">로그인</RouterLink>
            <RouterLink class="btn btn-sm btn-moi" to="/signup">시작하기</RouterLink>
          </template>
        </div>
      </div>
    </div>
  </nav>
</template>

<style scoped>
.moi-nav {
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: saturate(180%) blur(10px);
  border-bottom: 1px solid var(--moi-border);
  padding: 0.65rem 0;
  /* 화면 안의 sticky 카드(챌린지 멤버 목록 등, z-index 1020)보다 위에: 프로필 메뉴가 가려지지 않게 */
  z-index: 1030;
}
.logo-mark {
  width: 34px; height: 34px; border-radius: 10px;
  display: inline-flex; align-items: center; justify-content: center;
  background: linear-gradient(135deg, #1f5eff 0%, #0b1f3a 100%);
  color: #fff; font-size: 1.05rem;
}
.brand-text { font-weight: 800; font-size: 1.25rem; color: var(--moi-navy); letter-spacing: -0.03em; }
.nav-link { font-weight: 600; color: #4e5968; border-radius: 8px; padding: 0.45rem 0.8rem !important; }
.nav-link:hover { color: var(--moi-navy); background: #f2f4f7; }
.nav-link.active, .nav-link.router-link-active { color: var(--moi-primary) !important; background: var(--moi-primary-soft); }
/* 넓은 화면 + 마우스: 메뉴에 올리면 열림 (좁은 화면·터치는 지금처럼 눌러서 열기) */
@media (min-width: 992px) and (hover: hover) {
  .hover-dropdown:hover > .dropdown-menu { display: block; margin-top: 0; top: 100%; }
  .hover-dropdown:hover > .dropdown-menu-end { right: 0; left: auto; } /* 내 이름 메뉴가 화면 오른쪽 밖으로 나가지 않게 */
  /* 메뉴 이름과 목록 사이 틈에서 마우스가 빠져 닫히지 않게 */
  .hover-dropdown > .dropdown-menu::before { content: ''; position: absolute; left: 0; right: 0; top: -10px; height: 10px; }
}
.moi-menu { border: 1px solid var(--moi-border); border-radius: 14px; padding: 0.4rem; min-width: 260px; box-shadow: 0 12px 32px rgba(16, 24, 40, 0.1); }
.moi-menu .dropdown-item { display: flex; gap: 0.75rem; align-items: center; border-radius: 10px; padding: 0.55rem 0.7rem; }
.moi-menu .dropdown-item i {
  width: 34px; height: 34px; border-radius: 10px; flex-shrink: 0;
  display: inline-flex; align-items: center; justify-content: center;
  background: var(--moi-primary-soft); color: var(--moi-primary);
}
.moi-menu .dropdown-item span { display: flex; flex-direction: column; line-height: 1.25; }
.moi-menu .dropdown-item small { color: var(--moi-text-sub); font-size: 0.76rem; }
.moi-menu .dropdown-item:active, .moi-menu .dropdown-item.router-link-active { background: var(--moi-primary-soft); color: var(--moi-navy); }
.user-chip { display: inline-flex; align-items: center; gap: 0.45rem; background: #f2f4f7; border: 0; color: var(--moi-navy); }
.dropdown-menu-end { border-radius: 12px; border-color: var(--moi-border); box-shadow: 0 12px 32px rgba(16, 24, 40, 0.1); }
</style>
