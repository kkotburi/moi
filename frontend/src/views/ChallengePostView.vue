<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import {
  createChallengeComment, deleteChallengeComment, deleteChallengePost, fetchChallengePost, likeChallengePost,
  unlikeChallengePost, updateChallengePost,
} from '@/api/challenges'
import UserLink from '@/components/UserLink.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import CommentSection from '@/components/CommentSection.vue'
import RelevanceBadge from '@/components/RelevanceBadge.vue'
import { dateTime, relativeTime } from '@/utils/format'
import { errorMessage, loadErrorMessage } from '@/utils/error'
import { formProblem } from '@/utils/formCheck'
import LoadState from '@/components/LoadState.vue'
import FormAlert from '@/components/FormAlert.vue'
import PostImageGallery from '@/components/PostImageGallery.vue'
import PostImagePicker from '@/components/PostImagePicker.vue'
import { MAX_POST_LENGTH } from '@/utils/limits'
import { askConfirm, showAlert } from '@/utils/dialog'
import { useLoader } from '@/composables/useLoader'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const { id, postId } = route.params
const post = ref(null)
const editing = ref(false)
const form = reactive({ title: '', content: '', images: [], remove_images: [] })
const { error: loadError, missing, run } = useLoader((e) => loadErrorMessage(e, '글'))
const saving = ref(false) // 수정 저장은 AI 확인을 거쳐 오래 걸리므로 중복 제출을 막음
const removing = ref(false)
const formError = ref('')

async function load() {
  const res = await run(() => fetchChallengePost(id, postId))
  if (res) post.value = res.data // 실패하면 이미 보고 있던 글은 그대로 두고 위에 알림만 보임
}

function startEdit() {
  Object.assign(form, { title: post.value.title, content: post.value.content, images: [], remove_images: [] })
  formError.value = ''
  editing.value = true
}

async function save(event) {
  if (saving.value) return
  formError.value = formProblem(event.target)
  if (formError.value) return
  saving.value = true
  try {
    await updateChallengePost(id, postId, form)
    editing.value = false
    await load()
  } catch (e) {
    formError.value = errorMessage(e) // 고친 내용은 그대로 둠
  } finally {
    saving.value = false
  }
}

const liking = ref(false)
async function toggleLike() {
  if (!auth.isLoggedIn) {
    router.push({ name: 'login', query: { next: route.fullPath } })
    return
  }
  if (liking.value) return
  liking.value = true
  try {
    await (post.value.is_liked ? unlikeChallengePost : likeChallengePost)(id, postId)
    await load()
  } catch (e) {
    showAlert(errorMessage(e))
  } finally {
    liking.value = false
  }
}

async function remove() {
  if (removing.value || !(await askConfirm('글을 삭제할까요?', { okText: '삭제', danger: true }))) return
  removing.value = true
  try {
    await deleteChallengePost(id, postId)
    router.push({ name: 'challenge', params: { id } })
  } catch (e) {
    showAlert(errorMessage(e, '삭제하지 못했어요.'))
  } finally {
    removing.value = false
  }
}

async function addComment(content) {
  try {
    await createChallengeComment(id, postId, content)
  } catch (e) {
    showAlert(errorMessage(e))
    return false
  }
  await load()
  return true
}

async function removeComment(commentId) {
  if (!(await askConfirm('댓글을 삭제할까요?', { okText: '삭제', danger: true }))) return
  try {
    await deleteChallengeComment(id, postId, commentId)
    await load()
  } catch (e) {
    showAlert(errorMessage(e, '삭제하지 못했어요.'))
  }
}

onMounted(load)
</script>

<template>
  <RouterLink :to="{ name: 'challenge', params: { id } }" class="back-link"><i class="bi bi-arrow-left"></i>챌린지로 돌아가기</RouterLink>
  <div v-if="loadError && !missing && post" class="alert alert-warning d-flex justify-content-between align-items-center gap-2" role="alert">
    <span>{{ loadError }}</span>
    <button type="button" class="btn btn-sm btn-outline-secondary text-nowrap" @click="load">다시 시도</button>
  </div>
  <p v-if="missing" class="text-secondary">{{ loadError }}</p>
  <LoadState v-else-if="loadError && !post" :error="loadError" @retry="load" />
  <div v-else-if="post" class="row justify-content-center">
    <div class="col-lg-9">
      <article class="card"><div class="card-body p-4 p-lg-5">
        <template v-if="!editing">
          <div class="d-flex justify-content-between align-items-start gap-2 mb-3">
            <h3 class="fw-bold mb-0">{{ post.title }}</h3>
            <span v-if="post.is_private" class="badge text-bg-secondary"><i class="bi bi-lock me-1"></i>비공개 메모</span>
            <RelevanceBadge v-else :relevance="post.relevance" :label="post.relevance_display" />
          </div>
          <div class="d-flex align-items-center gap-2 mb-4">
            <UserAvatar :user="post.author" :size="36" />
            <div class="lh-sm">
              <UserLink :user="post.author" class="fw-semibold text-reset" />
              <div class="small text-secondary">{{ dateTime(post.created_at) }}<template v-if="post.updated_at !== post.created_at"> · 수정됨</template></div>
            </div>
            <div v-if="auth.user?.id === post.author.id" class="ms-auto d-flex gap-1">
              <button type="button" class="btn btn-sm btn-outline-secondary" aria-label="글 수정" title="글 수정" @click="startEdit"><i class="bi bi-pencil" aria-hidden="true"></i></button>
              <button type="button" class="btn btn-sm btn-outline-danger" :disabled="removing" aria-label="글 삭제" title="글 삭제" @click="remove"><i class="bi bi-trash3" aria-hidden="true"></i></button>
            </div>
          </div>
          <div v-if="post.relevance_reason && !post.is_private" class="ai-note mb-4">
            <i class="bi bi-robot"></i><span><strong>AI 판단</strong> · {{ post.relevance_reason }}</span>
          </div>
          <PostImageGallery :images="post.images" />
          <p class="pre-wrap content">{{ post.content }}</p>
          <button v-if="!post.is_private" type="button" class="like-btn" :class="{ on: post.is_liked }" :disabled="liking"
                  :aria-label="`좋아요 ${post.like_count}`" :aria-pressed="post.is_liked" data-test="post-like" @click="toggleLike">
            <i class="bi" :class="post.is_liked ? 'bi-heart-fill' : 'bi-heart'"></i>{{ post.like_count }}
          </button>
        </template>
        <form v-else novalidate @submit.prevent="save">
          <input v-model="form.title" class="form-control form-control-lg fw-bold mb-2" maxlength="100" required data-label="제목" />
          <textarea v-model="form.content" class="form-control mb-1" rows="8" :maxlength="MAX_POST_LENGTH" required data-label="내용"></textarea>
          <div class="small text-secondary text-end mb-2">{{ form.content.length.toLocaleString() }} / {{ MAX_POST_LENGTH.toLocaleString() }}자</div>
          <PostImagePicker v-model="form.images" v-model:removed="form.remove_images" :existing="post.images" :disabled="saving" class="mb-3" />
          <p v-if="!post.is_private" class="small text-secondary"><i class="bi bi-robot me-1"></i>내용을 바꾸면 AI가 관련도를 다시 표시해요.</p>
          <FormAlert :message="formError" />
          <div class="d-flex gap-2">
            <button type="submit" class="btn btn-moi" :disabled="saving">{{ saving ? (post.is_private ? '저장 중' : 'AI 확인 중') : '저장' }}</button>
            <button type="button" class="btn btn-outline-secondary" :disabled="saving" @click="editing = false">취소</button>
          </div>
        </form>
        <CommentSection v-if="!post.is_private" :comments="post.comments" @submit="addComment" @delete="removeComment" />
        <p v-else class="small text-secondary mt-4 mb-0"><i class="bi bi-lock me-1"></i>나만 보는 메모예요. 댓글·좋아요·AI 판단·검색에서 빠져요.</p>
      </div></article>
    </div>
  </div>
</template>

<style scoped>
.content { font-size: 1.02rem; line-height: 1.75; }
.ai-note { display: flex; gap: 0.6rem; background: var(--moi-well); border-radius: var(--moi-radius); padding: 0.75rem 0.9rem; font-size: 0.88rem; color: var(--moi-text-soft); }
.ai-note i { color: var(--moi-primary); }
</style>
