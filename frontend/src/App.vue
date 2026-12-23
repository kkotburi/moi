<script setup>
import { computed, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import NavBar from '@/components/NavBar.vue'
import AppDialog from '@/components/AppDialog.vue'
import { fetchMe } from '@/api/accounts'
import { useAuthStore } from '@/stores/auth'
import { watchIdle } from '@/utils/session'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const isHome = computed(() => route.name === 'home') // 홈은 화면 전체 폭
// 가계부로 바로 가는 버튼: 이미 가계부거나 로그인·가입 화면이면 숨김
const showShortcut = computed(() => route.name && route.name !== 'ledger' && !route.meta.guestOnly)

// 30분 동안 쓰지 않으면 로그아웃. 서버의 토큰은 같은 계정의 다른 탭도 쓰므로 지우지 않고 이 탭만 로그아웃함
onBeforeUnmount(watchIdle({
  onIdle() {
    auth.clear()
    router.replace({ name: 'login', query: { next: router.currentRoute.value.fullPath, idle: '1' } })
  },
  onPing: () => fetchMe().catch(() => {}), // 만료됐으면 api/client.js 가 로그아웃 처리
}))
</script>

<template>
  <NavBar />
  <main :class="isHome ? '' : 'container py-4 py-lg-5'">
    <!-- 주소가 바뀌면 화면을 새로 만듦: 챌린지에서 다른 챌린지로 바로 가도 앞 챌린지가 남지 않게 (조건·탭만 바뀌면 그대로) -->
    <RouterView :key="$route.path" />
  </main>
  <footer class="moi-footer" :class="{ 'mt-0': isHome }">
    <div class="container d-flex flex-column flex-md-row justify-content-between gap-2">
      <div>
        <strong class="text-dark">모이</strong> · 소비 습관을 알고 함께 아끼는 절약 서비스
        <div>모이는 금융 상품을 판매하거나 투자를 권유하지 않으며, 분석 결과는 참고용입니다.</div>
      </div>
      <div class="text-md-end">
        데이터 출처: 한국소비자원 참가격 · 행정안전부 착한가격업소 · 소상공인시장진흥공단 상가(상권)정보<br />
        한국은행 ECOS 소비자물가지수 · 국가데이터처 KOSIS 가계동향조사
      </div>
    </div>
  </footer>
  <RouterLink v-if="showShortcut" to="/ledger" class="ledger-shortcut"><i class="bi bi-pencil-square"></i>지출 기록하기</RouterLink>
  <AppDialog />
</template>

<style>
/* 내용이 짧아도 푸터가 화면 맨 아래에 붙도록 */
#app { min-height: 100vh; display: flex; flex-direction: column; }
#app > main { flex: 1 0 auto; }
#app > main.container { max-width: 1240px; }
.moi-footer {
  border-top: 1px solid var(--moi-border);
  background: var(--moi-surface);
  color: var(--moi-text-sub);
  font-size: 0.8125rem;
  padding: 2.25rem 0;
  margin-top: 2rem;
}
.ledger-shortcut { display: none; }
@media (min-width: 992px) {
  .moi-footer { padding-bottom: 6rem; } /* 오른쪽 아래 버튼에 글이 가리지 않게 */
  .ledger-shortcut {
    position: fixed; right: 0; bottom: 0; z-index: 1025; /* 메뉴(1030)보다 아래 */
    display: inline-flex; align-items: center; gap: 0.75rem; padding: 1.25rem 1.5rem;
    background: var(--moi-aqua); color: var(--moi-navy); font-weight: 600; text-decoration: none;
    border-radius: 12px 0 0 0;
  }
  .ledger-shortcut:hover { background: var(--moi-aqua-hover); color: var(--moi-navy); }
  .ledger-shortcut:focus-visible { outline-offset: -5px; }
}
</style>
