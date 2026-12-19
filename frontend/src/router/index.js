import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes = [
  { path: '/', name: 'home', component: () => import('@/views/HomeView.vue') },
  // 회원
  { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { guestOnly: true } },
  { path: '/signup', name: 'signup', component: () => import('@/views/SignupView.vue'), meta: { guestOnly: true } },
  { path: '/settings', name: 'settings', component: () => import('@/views/ProfileEditView.vue'), meta: { requiresAuth: true } },
  { path: '/profiles/:username', name: 'profile', component: () => import('@/views/ProfileView.vue') },
  // 커뮤니티
  { path: '/community', name: 'posts', component: () => import('@/views/PostListView.vue') },
  { path: '/community/new', name: 'post-new', component: () => import('@/views/PostFormView.vue'), meta: { requiresAuth: true } },
  { path: '/community/:id', name: 'post', component: () => import('@/views/PostDetailView.vue') },
  { path: '/community/:id/edit', name: 'post-edit', component: () => import('@/views/PostFormView.vue'), meta: { requiresAuth: true } },
  // 가계부
  { path: '/ledger', name: 'ledger', component: () => import('@/views/LedgerView.vue'), meta: { requiresAuth: true } },
  { path: '/analysis', name: 'analysis', component: () => import('@/views/AnalysisView.vue'), meta: { requiresAuth: true } },
  // 가격·식당 (외부 데이터)
  { path: '/products', name: 'products', component: () => import('@/views/ProductListView.vue') },
  { path: '/products/:id', name: 'product', component: () => import('@/views/ProductDetailView.vue') },
  { path: '/shops', name: 'shops', component: () => import('@/views/ShopListView.vue') },
  // 소비 MBTI
  { path: '/mbti', name: 'mbti', component: () => import('@/views/MbtiView.vue'), meta: { requiresAuth: true } },
  { path: '/mbti/quiz', name: 'mbti-quiz', component: () => import('@/views/MbtiQuizView.vue'), meta: { requiresAuth: true } },
  // 시뮬레이션
  { path: '/coach', name: 'coach', component: () => import('@/views/CoachView.vue'), meta: { requiresAuth: true } },
  { path: '/simulation', name: 'simulation', component: () => import('@/views/SimulationView.vue'), meta: { requiresAuth: true } },
  // 챌린지
  { path: '/challenges', name: 'challenges', component: () => import('@/views/ChallengeListView.vue') },
  { path: '/challenges/plan', name: 'challenge-plan', component: () => import('@/views/ChallengePlanView.vue'), meta: { requiresAuth: true } },
  { path: '/challenges/recommend', name: 'challenge-recommend', component: () => import('@/views/ChallengeRecommendView.vue'), meta: { requiresAuth: true } },
  { path: '/challenges/new', name: 'challenge-new', component: () => import('@/views/ChallengeFormView.vue'), meta: { requiresAuth: true } },
  { path: '/challenges/:id', name: 'challenge', component: () => import('@/views/ChallengeDetailView.vue') },
  { path: '/challenges/:id/edit', name: 'challenge-edit', component: () => import('@/views/ChallengeFormView.vue'), meta: { requiresAuth: true } },
  { path: '/challenges/:id/posts/:postId', name: 'challenge-post', component: () => import('@/views/ChallengePostView.vue') },
  // 없는 주소
  { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFoundView.vue') },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (auth.isLoggedIn && !auth.user) await auth.loadMe()
  if (to.meta.requiresAuth && !auth.isLoggedIn) {
    return { name: 'login', query: { next: to.fullPath } }
  }
  if (to.meta.guestOnly && auth.isLoggedIn) return { name: 'home' }
})

export default router
