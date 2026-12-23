import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const routes = [
  { path: '/', name: 'home', component: () => import('@/views/HomeView.vue') },
  // 회원
  { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { guestOnly: true } },
  { path: '/signup', name: 'signup', component: () => import('@/views/SignupView.vue'), meta: { guestOnly: true } },
  { path: '/settings', name: 'settings', component: () => import('@/views/ProfileEditView.vue'), meta: { requiresAuth: true } },
  { path: '/profiles/:username', name: 'profile', component: () => import('@/views/ProfileView.vue') },
  // 커뮤니티는 12/19 회의로 없앰 (챌린지 게시판이 커뮤니티 역할). 예전 주소는 챌린지로 보냄
  { path: '/community/:rest(.*)*', redirect: '/challenges' },
  // 가계부
  { path: '/ledger', name: 'ledger', component: () => import('@/views/LedgerView.vue'), meta: { requiresAuth: true } },
  { path: '/analysis', name: 'analysis', component: () => import('@/views/AnalysisView.vue'), meta: { requiresAuth: true } },
  // 가격·식당 (외부 데이터)
  { path: '/products', name: 'products', component: () => import('@/views/ProductListView.vue') },
  { path: '/products/:id', name: 'product', component: () => import('@/views/ProductDetailView.vue') },
  { path: '/shops', name: 'shops', component: () => import('@/views/ShopListView.vue') },
  { path: '/nearby', name: 'nearby', component: () => import('@/views/NearbyView.vue') },
  // 소비 MBTI
  // 내 결과 화면. 로그인 전에는 볼 결과가 없으니 로그인 화면 대신 간이 검사로 보냄
  { path: '/mbti', name: 'mbti', component: () => import('@/views/MbtiView.vue'), meta: { requiresAuth: true, guestTo: 'mbti-quiz' } },
  // 간이 검사는 로그인 없이도 해 볼 수 있음 (결과 저장은 가입한 뒤)
  { path: '/mbti/quiz', name: 'mbti-quiz', component: () => import('@/views/MbtiQuizView.vue') },
  // 시뮬레이션은 하나로 합침: 예전 주소(/simulation)는 규칙 시뮬레이션으로 보냄
  { path: '/simulation', redirect: { name: 'challenge-plan' } },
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

// 뒤로 갈 때 목록을 다 불러와 화면이 길어질 때까지 잠깐(최대 1.5초) 기다렸다가 보던 자리로
async function waitForHeight(saved) {
  for (let i = 0; i < 15 && document.documentElement.scrollHeight < saved.top + window.innerHeight; i += 1) {
    await new Promise((resolve) => { setTimeout(resolve, 100) })
  }
  return saved
}

const router = createRouter({
  history: createWebHistory(),
  routes,
  // 뒤로 가면 보던 자리로, 같은 화면에서 조건·탭만 바뀌면 그대로, 새 화면은 맨 위부터
  scrollBehavior: (to, from, saved) => (saved?.top ? waitForHeight(saved) : null) || (to.path === from.path ? false : { top: 0 }),
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (auth.isLoggedIn && !auth.user) await auth.loadMe()
  if (to.meta.requiresAuth && !auth.isLoggedIn) {
    if (to.meta.guestTo) return { name: to.meta.guestTo }
    return { name: 'login', query: { next: to.fullPath } }
  }
  if (to.meta.guestOnly && auth.isLoggedIn) return { name: 'home' }
})

export default router
