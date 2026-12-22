<script setup>
import { computed } from 'vue'
import { periodProgress, won } from '@/utils/format'

// viewerPrefix: 다른 사람 프로필처럼 '참여 중'이 그 사람 이야기로 읽힐 수 있는 곳에서 '나도'를 붙임 (is_member 는 보는 사람 기준)
const props = defineProps({ challenge: { type: Object, required: true }, viewerPrefix: { type: String, default: '' } })
const STATUS = {
  upcoming: { label: '시작 전', cls: 'text-bg-warning' },
  ongoing: { label: '진행 중', cls: 'badge-primary-soft' },
  ended: { label: '종료', cls: 'text-bg-secondary' },
}
const progress = computed(() => periodProgress(props.challenge.start_on, props.challenge.end_on))
// 목표 횟수 챌린지 (설명 줄 대신 목표 칸에 '일주일에 3회 이하'를 보여 줌)
const hasCount = computed(() => props.challenge.target_count !== null && props.challenge.target_count !== undefined)
// '무엇을'과 목표 문구가 같으면(규칙 챌린지) 한 번만
const targetLine = computed(() => (!hasCount.value && props.challenge.target_text !== props.challenge.what ? props.challenge.target_text : ''))
const full = computed(() => props.challenge.max_members && props.challenge.member_count >= props.challenge.max_members)
</script>

<template>
  <RouterLink :to="{ name: 'challenge', params: { id: challenge.id } }" class="text-decoration-none text-reset">
    <div class="card h-100 card-link-hover challenge-card">
      <div class="card-body d-flex flex-column">
        <div class="d-flex justify-content-between align-items-center mb-3">
          <span class="badge text-bg-light"><i class="bi bi-tag me-1"></i>{{ challenge.category_name }}</span>
          <span class="badge" :class="STATUS[challenge.status].cls">{{ STATUS[challenge.status].label }}</span>
        </div>
        <h6 class="fw-bold mb-1 title">{{ challenge.title }}</h6>
        <p class="small text-secondary mb-3">{{ challenge.what }}<template v-if="targetLine"> · {{ targetLine }}</template></p>

        <div class="mt-auto">
          <div v-if="challenge.target_amount" class="target mb-3">
            <span class="small text-secondary">목표 금액</span>
            <span class="fw-bold text-moi">{{ won(challenge.target_amount) }}</span>
          </div>
          <div v-else-if="hasCount" class="target mb-3" data-test="target-count">
            <span class="small text-secondary">목표 횟수</span>
            <span class="fw-bold text-moi">{{ challenge.target_text }}</span>
          </div>
          <div class="d-flex justify-content-between small text-secondary mb-1">
            <span><i class="bi bi-calendar3 me-1"></i>{{ challenge.start_on.slice(5) }} ~ {{ challenge.end_on.slice(5) }}</span>
            <span>{{ challenge.duration_days }}일</span>
          </div>
          <div class="progress" style="height: 5px"><div class="progress-bar" :style="{ width: `${progress * 100}%` }"></div></div>
          <p v-if="challenge.reason" class="small reason mt-3 mb-0" data-test="recommend-reason"><i class="bi bi-stars me-1"></i>{{ challenge.reason }}</p>
        </div>
      </div>
      <div class="card-footer small text-secondary d-flex gap-3">
        <span v-if="challenge.is_solo"><i class="bi bi-person me-1"></i>혼자</span>
        <span v-else><i class="bi bi-people me-1"></i>{{ challenge.member_count }}<template v-if="challenge.max_members">/{{ challenge.max_members }}</template></span>
        <span><i class="bi bi-heart me-1"></i>{{ challenge.like_count }}</span>
        <span><i class="bi bi-chat me-1"></i>{{ challenge.post_count }}</span>
        <!-- 끝난 챌린지는 '모집 마감'·'참여 중' 대신 참여했는지만 -->
        <span v-if="challenge.status === 'ended'" class="ms-auto">{{ challenge.is_member ? `${viewerPrefix}참여했어요` : '' }}</span>
        <span v-else-if="challenge.is_solo" class="ms-auto">{{ challenge.is_member ? '하는 중' : '' }}</span>
        <span v-else-if="!challenge.is_recruiting || full" class="ms-auto text-negative fw-semibold">모집 마감</span>
        <span v-else-if="challenge.is_member" class="ms-auto text-moi fw-semibold">{{ viewerPrefix }}참여 중</span>
      </div>
    </div>
  </RouterLink>
</template>

<style scoped>
.title { font-size: 1.02rem; line-height: 1.4; }
.target {
  display: flex; justify-content: space-between; align-items: center;
  background: var(--moi-surface); border-radius: var(--moi-radius); padding: 0.55rem 0.75rem;
}
.reason { background: var(--moi-surface); color: var(--moi-primary-dark); border-radius: var(--moi-radius); padding: 0.5rem 0.7rem; }
</style>
