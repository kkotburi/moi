<script setup>
import NavBar from '@/components/NavBar.vue'
</script>

<template>
  <NavBar />
  <main class="container py-4 py-lg-5">
    <!-- 주소가 바뀌면 화면을 새로 만듦: 챌린지에서 다른 챌린지로 바로 가도 앞 챌린지가 남지 않게 (조건·탭만 바뀌면 그대로) -->
    <RouterView :key="$route.path" />
  </main>
  <footer class="moi-footer">
    <div class="container d-flex flex-column flex-md-row justify-content-between gap-2">
      <div>
        <strong class="text-dark">모이</strong> · 소비 습관을 알고 함께 아끼는 절약 서비스
        <div>모이는 금융 상품을 판매하거나 투자를 권유하지 않으며, 분석 결과는 참고용입니다.</div>
      </div>
      <div class="text-md-end">
        데이터 출처: 한국소비자원 참가격 · 행정안전부 착한가격업소<br />
        한국은행 ECOS 소비자물가지수 · 국가데이터처 KOSIS 가계동향조사
      </div>
    </div>
  </footer>
</template>

<style>
/* 내용이 짧아도 푸터가 화면 맨 아래에 붙도록 */
#app { min-height: 100vh; display: flex; flex-direction: column; }
#app > main { flex: 1 0 auto; }
.moi-footer {
  border-top: 1px solid var(--moi-border);
  background: #fff;
  color: var(--moi-text-sub);
  font-size: 0.8rem;
  padding: 1.5rem 0;
  margin-top: 2rem;
}
</style>
