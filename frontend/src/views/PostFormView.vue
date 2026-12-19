<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { createPost, fetchPost, updatePost } from '@/api/posts'
import { errorMessage } from '@/utils/error'
import { MAX_POST_LENGTH } from '@/utils/limits'
import PageHeader from '@/components/PageHeader.vue'

const route = useRoute()
const router = useRouter()
const isEdit = !!route.params.id
const form = reactive({ title: '', content: '' })
const error = ref('')
const submitting = ref(false)
// 수정할 글을 다 불러오기 전에는 저장 버튼을 막음 (빈 내용으로 덮어쓰지 않게)
const ready = ref(!isEdit)
const loadError = ref('')

async function loadPost() {
  loadError.value = ''
  try {
    const { data } = await fetchPost(route.params.id)
    Object.assign(form, { title: data.title, content: data.content })
    ready.value = true
  } catch (e) {
    loadError.value = errorMessage(e, '수정할 글을 불러오지 못했어요.')
  }
}

onMounted(() => {
  if (isEdit) loadPost()
})

async function submit() {
  if (!ready.value || submitting.value) return
  submitting.value = true
  error.value = ''
  try {
    const { data } = isEdit ? await updatePost(route.params.id, form) : await createPost(form)
    router.push({ name: 'post', params: { id: data.id } })
  } catch (e) {
    error.value = errorMessage(e) // 입력한 내용은 그대로 둠
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="row justify-content-center">
    <div class="col-lg-8">
      <PageHeader :title="isEdit ? '글 수정' : '글쓰기'" icon="bi-pencil-square" subtitle="절약 팁, 소비 고민, 챌린지 후기를 자유롭게 나눠 주세요" />
      <div v-if="loadError" class="alert alert-warning d-flex justify-content-between align-items-center gap-2">
        <span>{{ loadError }}</span>
        <button type="button" class="btn btn-sm btn-outline-secondary" @click="loadPost">다시 시도</button>
      </div>
      <form class="card" @submit.prevent="submit"><div class="card-body p-4">
        <input v-model="form.title" class="form-control form-control-lg fw-bold mb-3" maxlength="100" placeholder="제목을 입력하세요" required />
        <textarea v-model="form.content" class="form-control mb-1" rows="12" :maxlength="MAX_POST_LENGTH" placeholder="내용을 입력하세요" required></textarea>
        <div class="small text-secondary text-end mb-3">{{ form.content.length.toLocaleString() }} / {{ MAX_POST_LENGTH.toLocaleString() }}자</div>
        <p v-if="error" class="text-danger small">{{ error }}</p>
        <div class="d-flex gap-2 justify-content-end">
          <button type="button" class="btn btn-outline-secondary" @click="router.back()">취소</button>
          <button type="submit" class="btn btn-moi px-4" :disabled="!ready || submitting">{{ isEdit ? '수정하기' : '올리기' }}</button>
        </div>
      </div></form>
    </div>
  </div>
</template>
