<script setup>
// 불러오는 중이면 스피너, 실패하면 다시 시도 버튼, 다시 불러올 때는 기존 내용을 흐리게 보여 줌
import { ref, watch } from 'vue'

const props = defineProps({
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
})
const emit = defineEmits(['retry'])
const loadedOnce = ref(false)
watch(() => [props.loading, props.error], ([loading, error]) => {
  if (!loading && !error) loadedOnce.value = true
}, { immediate: true })
</script>

<template>
  <div v-if="error" class="card load-error">
    <div class="card-body text-center py-5">
      <span class="stat-icon warning mb-3"><i class="bi bi-wifi-off"></i></span>
      <p class="text-secondary mb-3">{{ error }}</p>
      <button class="btn btn-sm btn-outline-secondary" @click="emit('retry')"><i class="bi bi-arrow-clockwise me-1"></i>다시 시도</button>
    </div>
  </div>
  <div v-else-if="loading && !loadedOnce" class="text-center py-5 text-secondary" role="status">
    <div class="spinner-border spinner-border-sm text-primary me-2"></div>불러오는 중
  </div>
  <div v-else class="load-body" :class="{ reloading: loading }" :aria-busy="loading">
    <slot />
  </div>
</template>

<style scoped>
.load-body { transition: opacity 0.15s; }
.reloading { opacity: 0.5; pointer-events: none; }
</style>
