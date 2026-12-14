<script setup>
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { createPost, fetchPost, updatePost } from '@/api/posts'
import { errorMessage } from '@/utils/error'
import PageHeader from '@/components/PageHeader.vue'

const route = useRoute()
const router = useRouter()
const isEdit = !!route.params.id
const form = reactive({ title: '', content: '' })
const error = ref('')

onMounted(async () => {
  if (!isEdit) return
  const { data } = await fetchPost(route.params.id)
  Object.assign(form, { title: data.title, content: data.content })
})

async function submit() {
  try {
    const { data } = isEdit ? await updatePost(route.params.id, form) : await createPost(form)
    router.push({ name: 'post', params: { id: data.id } })
  } catch (e) {
    error.value = errorMessage(e)
  }
}
</script>

<template>
  <div class="row justify-content-center">
    <div class="col-lg-8">
      <PageHeader :title="isEdit ? '글 수정' : '글쓰기'" icon="bi-pencil-square" subtitle="절약 팁, 소비 고민, 챌린지 후기를 자유롭게 나눠 주세요" />
      <form class="card" @submit.prevent="submit"><div class="card-body p-4">
        <input v-model="form.title" class="form-control form-control-lg fw-bold mb-3" maxlength="100" placeholder="제목을 입력하세요" required />
        <textarea v-model="form.content" class="form-control mb-1" rows="12" placeholder="내용을 입력하세요" required></textarea>
        <div class="small text-secondary text-end mb-3">{{ form.content.length }}자</div>
        <p v-if="error" class="text-danger small">{{ error }}</p>
        <div class="d-flex gap-2 justify-content-end">
          <button type="button" class="btn btn-outline-secondary" @click="router.back()">취소</button>
          <button class="btn btn-moi px-4">{{ isEdit ? '수정하기' : '올리기' }}</button>
        </div>
      </div></form>
    </div>
  </div>
</template>
