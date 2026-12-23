<script setup>
// 게시글 사진 고르기 (12/22): 올리기 전 미리보기, 하나씩 빼기, 글 하나에 MAX_POST_IMAGES 장까지
// v-model = 새로 올릴 File 목록, v-model:removed = 지울 기존 사진 id 목록, existing = 이미 올린 사진 [{id, url}]
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { MAX_IMAGE_BYTES, MAX_POST_IMAGES } from '@/utils/limits'

const props = defineProps({ existing: { type: Array, default: () => [] }, disabled: Boolean })
const files = defineModel({ type: Array, default: () => [] })
const removed = defineModel('removed', { type: Array, default: () => [] })

const TYPES = ['image/jpeg', 'image/png', 'image/webp']
const input = ref(null)
const message = ref('')
const urls = new Map() // File → 미리보기 주소 (빼거나 화면을 떠나면 해제)

const kept = computed(() => props.existing.filter((image) => !removed.value.includes(image.id)))
const count = computed(() => kept.value.length + files.value.length)
const left = computed(() => MAX_POST_IMAGES - count.value)
const previews = computed(() => files.value.map((file) => {
  if (!urls.has(file)) urls.set(file, URL.createObjectURL(file))
  return { file, url: urls.get(file) }
}))

watch(files, (list) => {
  for (const [file, url] of urls) {
    if (!list.includes(file)) {
      URL.revokeObjectURL(url)
      urls.delete(file)
    }
  }
})
onBeforeUnmount(() => urls.forEach((url) => URL.revokeObjectURL(url)))

function choose(event) {
  const picked = [...event.target.files]
  event.target.value = '' // 같은 사진을 다시 고를 수 있게
  const problems = []
  const okay = picked.filter((file) => {
    if (!TYPES.includes(file.type)) return problems.push(`${file.name}: JPG, PNG, WEBP 사진만 올릴 수 있어요.`) && false
    if (file.size > MAX_IMAGE_BYTES) return problems.push(`${file.name}: 사진은 5MB까지 올릴 수 있어요.`) && false
    return true
  })
  if (okay.length > left.value) problems.push(`사진은 글 하나에 ${MAX_POST_IMAGES}장까지 올릴 수 있어요.`)
  files.value = [...files.value, ...okay.slice(0, Math.max(0, left.value))]
  message.value = problems.join(' ')
}

function dropNew(file) {
  files.value = files.value.filter((f) => f !== file)
  message.value = ''
}
function dropExisting(image) {
  removed.value = [...removed.value, image.id]
  message.value = ''
}
</script>

<template>
  <div class="picker" data-test="image-picker">
    <div v-if="count" class="thumbs mb-2">
      <div v-for="image in kept" :key="`old-${image.id}`" class="thumb">
        <img :src="image.url" alt="올린 사진" />
        <button type="button" class="drop" :disabled="disabled" aria-label="사진 빼기" title="사진 빼기" @click="dropExisting(image)"><i class="bi bi-x-lg" aria-hidden="true"></i></button>
      </div>
      <div v-for="p in previews" :key="p.url" class="thumb" data-test="image-preview">
        <img :src="p.url" :alt="p.file.name" />
        <button type="button" class="drop" :disabled="disabled" aria-label="사진 빼기" title="사진 빼기" @click="dropNew(p.file)"><i class="bi bi-x-lg" aria-hidden="true"></i></button>
      </div>
    </div>
    <label class="btn btn-sm btn-outline-secondary mb-0" :class="{ disabled: disabled || left <= 0 }">
      <i class="bi bi-image me-1" aria-hidden="true"></i>사진 추가 <span class="text-secondary">{{ count }}/{{ MAX_POST_IMAGES }}</span>
      <input ref="input" type="file" class="visually-hidden" accept="image/jpeg,image/png,image/webp" multiple
             :disabled="disabled || left <= 0" data-test="image-input" @change="choose" />
    </label>
    <p v-if="message" class="small text-danger mt-2 mb-0" data-test="image-message">{{ message }}</p>
  </div>
</template>

<style scoped>
.thumbs { display: grid; grid-template-columns: repeat(auto-fill, minmax(72px, 1fr)); gap: 0.5rem; max-width: 520px; }
.thumb { position: relative; aspect-ratio: 1; border-radius: var(--moi-radius); overflow: hidden; background: var(--moi-well); }
.thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
.drop {
  position: absolute; top: 4px; right: 4px; width: 22px; height: 22px; border: 0; border-radius: 50%;
  background: rgba(0, 0, 0, 0.6); color: #fff; font-size: 0.75rem; display: grid; place-items: center; padding: 0;
}
.drop:hover { background: rgba(0, 0, 0, 0.8); }
</style>
