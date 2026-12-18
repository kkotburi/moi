<script setup>
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { createComment, deleteComment, deletePost, fetchPost, likePost, unlikePost } from '@/api/posts'
import UserLink from '@/components/UserLink.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import CommentSection from '@/components/CommentSection.vue'
import { dateTime } from '@/utils/format'
import { errorMessage } from '@/utils/error'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const post = ref(null)
const notFound = ref(false)
const busy = ref(false) // 좋아요·삭제 중복 클릭 방지

async function load() {
  try {
    const { data } = await fetchPost(route.params.id)
    post.value = data
  } catch {
    notFound.value = true
  }
}

async function toggleLike() {
  if (!auth.isLoggedIn) return router.push({ name: 'login', query: { next: route.fullPath } })
  if (busy.value) return
  busy.value = true
  try {
    if (post.value.is_liked) await unlikePost(post.value.id)
    else await likePost(post.value.id)
    await load()
  } catch (e) {
    alert(errorMessage(e))
  } finally {
    busy.value = false
  }
}

async function remove() {
  if (busy.value || !confirm('글을 삭제할까요?')) return
  busy.value = true
  try {
    await deletePost(post.value.id)
    router.push({ name: 'posts' })
  } catch (e) {
    alert(errorMessage(e, '삭제하지 못했어요.'))
  } finally {
    busy.value = false
  }
}

async function addComment(content) {
  try {
    await createComment(post.value.id, content)
  } catch (e) {
    alert(errorMessage(e))
    return false
  }
  await load()
  return true
}

async function removeComment(id) {
  if (!confirm('댓글을 삭제할까요?')) return
  try {
    await deleteComment(post.value.id, id)
    await load()
  } catch (e) {
    alert(errorMessage(e, '삭제하지 못했어요.'))
  }
}

onMounted(load)
</script>

<template>
  <RouterLink to="/community" class="back-link"><i class="bi bi-arrow-left"></i>커뮤니티</RouterLink>
  <p v-if="notFound" class="text-secondary">글을 찾을 수 없어요.</p>
  <div v-else-if="post" class="row justify-content-center">
    <div class="col-lg-9">
      <article class="card"><div class="card-body p-4 p-lg-5">
        <h3 class="fw-bold mb-3">{{ post.title }}</h3>
        <div class="d-flex align-items-center gap-2 pb-4 mb-4 border-bottom">
          <UserAvatar :user="post.author" :size="40" />
          <div class="lh-sm">
            <UserLink :user="post.author" class="fw-semibold text-reset" />
            <div class="small text-secondary">{{ dateTime(post.created_at) }}<template v-if="post.updated_at !== post.created_at"> · 수정됨</template></div>
          </div>
          <div v-if="auth.user?.id === post.author.id" class="ms-auto d-flex gap-1">
            <RouterLink :to="{ name: 'post-edit', params: { id: post.id } }" class="btn btn-sm btn-outline-secondary"><i class="bi bi-pencil me-1"></i>수정</RouterLink>
            <button type="button" class="btn btn-sm btn-outline-danger" :disabled="busy" @click="remove"><i class="bi bi-trash3 me-1"></i>삭제</button>
          </div>
        </div>
        <p class="pre-wrap content">{{ post.content }}</p>
        <div class="text-center mt-4">
          <button type="button" class="like-btn" :class="{ on: post.is_liked }" :disabled="busy" @click="toggleLike">
            <i class="bi" :class="post.is_liked ? 'bi-heart-fill' : 'bi-heart'"></i>좋아요 {{ post.like_count }}
          </button>
        </div>
        <CommentSection :comments="post.comments" @submit="addComment" @delete="removeComment" />
      </div></article>
    </div>
  </div>
</template>

<style scoped>
.content { font-size: 1.02rem; line-height: 1.8; min-height: 6rem; }
</style>
