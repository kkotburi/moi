<script setup>
// 게시글·모임 게시글 공통 댓글 목록과 입력칸
import { ref } from 'vue'
import { useAuthStore } from '@/stores/auth'
import UserLink from './UserLink.vue'
import UserAvatar from './UserAvatar.vue'
import { relativeTime } from '@/utils/format'

defineProps({ comments: { type: Array, default: () => [] } })
const emit = defineEmits(['submit', 'delete'])
const auth = useAuthStore()
const content = ref('')

function submit() {
  if (!content.value.trim()) return
  emit('submit', content.value.trim())
  content.value = ''
}
</script>

<template>
  <section class="comments">
    <h6 class="fw-bold mb-3">댓글 <span class="text-moi">{{ comments.length }}</span></h6>

    <form v-if="auth.isLoggedIn" class="comment-form mb-4" @submit.prevent="submit">
      <UserAvatar v-if="auth.user" :user="auth.user" :size="34" />
      <input v-model="content" class="form-control" maxlength="300" placeholder="따뜻한 응원이나 질문을 남겨 주세요" />
      <button class="btn btn-moi text-nowrap" :disabled="!content.trim()">등록</button>
    </form>
    <p v-else class="small text-secondary mb-4">
      댓글을 쓰려면 <RouterLink to="/login" class="fw-semibold">로그인</RouterLink>해 주세요.
    </p>

    <div v-for="c in comments" :key="c.id" class="comment">
      <UserAvatar :user="c.author" :size="34" />
      <div class="flex-grow-1">
        <div class="d-flex align-items-center gap-2">
          <UserLink :user="c.author" class="fw-semibold small text-reset" />
          <span class="small text-secondary">{{ relativeTime(c.created_at) }}</span>
          <button v-if="auth.user?.id === c.author.id" class="btn btn-link btn-sm p-0 ms-auto text-secondary"
                  @click="emit('delete', c.id)"><i class="bi bi-trash3"></i></button>
        </div>
        <p class="pre-wrap mb-0 mt-1">{{ c.content }}</p>
      </div>
    </div>
    <p v-if="!comments.length" class="small text-secondary">아직 댓글이 없어요. 첫 댓글을 남겨 보세요.</p>
  </section>
</template>

<style scoped>
.comments { border-top: 1px solid var(--moi-border); margin-top: 2rem; padding-top: 1.5rem; }
.comment-form { display: flex; gap: 0.6rem; align-items: center; }
.comment { display: flex; gap: 0.75rem; padding: 0.9rem 0; border-bottom: 1px solid #f0f2f5; }
.comment:last-child { border-bottom: 0; }
</style>
