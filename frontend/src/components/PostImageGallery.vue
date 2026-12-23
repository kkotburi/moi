<script setup>
// 게시글 사진 보기 (12/22): 격자로 보여 주고, 누르면 크게 (← → 로 넘기기, Esc 로 닫기)
import { computed, onBeforeUnmount, ref, watch } from 'vue'

const props = defineProps({ images: { type: Array, default: () => [] } })
const open = ref(null) // 크게 보는 사진 번호

const layout = computed(() => (props.images.length === 1 ? 'one' : props.images.length === 2 ? 'two' : 'many'))

function show(index) { open.value = index }
function close() { open.value = null }
function step(delta) {
  const n = props.images.length
  open.value = (open.value + delta + n) % n
}
function onKey(event) {
  if (open.value === null) return
  if (event.key === 'Escape') close()
  else if (event.key === 'ArrowRight') step(1)
  else if (event.key === 'ArrowLeft') step(-1)
}
watch(open, (value) => {
  if (value === null) window.removeEventListener('keydown', onKey)
  else window.addEventListener('keydown', onKey)
})
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <div v-if="images.length" class="gallery mb-4" :class="layout" data-test="post-images">
    <button v-for="(image, i) in images" :key="image.id" type="button" class="tile" :aria-label="`사진 ${i + 1} 크게 보기`" @click="show(i)">
      <img :src="image.url" :alt="`사진 ${i + 1}`" loading="lazy" />
    </button>
  </div>
  <Teleport to="body">
    <div v-if="open !== null" class="viewer" role="dialog" aria-modal="true" aria-label="사진 크게 보기" data-test="image-viewer" @click.self="close">
      <img :src="images[open].url" :alt="`사진 ${open + 1}`" />
      <button type="button" class="ctl close" aria-label="닫기" @click="close"><i class="bi bi-x-lg" aria-hidden="true"></i></button>
      <template v-if="images.length > 1">
        <button type="button" class="ctl prev" aria-label="이전 사진" @click="step(-1)"><i class="bi bi-chevron-left" aria-hidden="true"></i></button>
        <button type="button" class="ctl next" aria-label="다음 사진" @click="step(1)"><i class="bi bi-chevron-right" aria-hidden="true"></i></button>
        <span class="counter">{{ open + 1 }} / {{ images.length }}</span>
      </template>
    </div>
  </Teleport>
</template>

<style scoped>
.gallery { display: grid; gap: 8px; border-radius: var(--moi-radius); overflow: hidden; }
.gallery.one { grid-template-columns: 1fr; max-width: 560px; }
.gallery.two { grid-template-columns: 1fr 1fr; }
.gallery.many { grid-template-columns: repeat(3, 1fr); }
.tile { border: 0; padding: 0; background: var(--moi-well); aspect-ratio: 1; cursor: zoom-in; }
.gallery.one .tile { aspect-ratio: auto; max-height: 480px; }
.tile img { width: 100%; height: 100%; object-fit: cover; display: block; }
.gallery.one .tile img { object-fit: contain; max-height: 480px; }
.viewer { position: fixed; inset: 0; z-index: 2000; background: rgba(0, 0, 0, 0.88); display: grid; place-items: center; }
.viewer img { max-width: 92vw; max-height: 86vh; object-fit: contain; border-radius: 6px; }
.ctl {
  position: absolute; border: 0; background: rgba(255, 255, 255, 0.14); color: #fff; width: 44px; height: 44px;
  border-radius: 50%; display: grid; place-items: center; font-size: 1.125rem;
}
.ctl:hover { background: rgba(255, 255, 255, 0.26); }
.close { top: 16px; right: 16px; }
.prev { left: 16px; top: 50%; transform: translateY(-50%); }
.next { right: 16px; top: 50%; transform: translateY(-50%); }
.counter { position: absolute; bottom: 18px; color: #fff; font-size: 0.875rem; opacity: 0.85; }
</style>
