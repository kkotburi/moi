<script setup>
// DRF PageNumberPagination 응답(count, next, previous)용 이전/다음 버튼
import { ref } from 'vue'

defineProps({ page: Number, hasNext: Boolean, hasPrev: Boolean })
const emit = defineEmits(['change'])
const nav = ref(null)
const HEADER_OFFSET = 80 // 위에 붙은 메뉴에 가리지 않게

// 목록 맨 아래에서 쪽을 넘기면 새 쪽의 첫 줄부터 보이도록 목록(바로 앞 요소) 위로 올림
function go(page) {
  emit('change', page)
  const rect = nav.value?.previousElementSibling?.getBoundingClientRect()
  if (!rect?.height || rect.top >= HEADER_OFFSET) return // 목록 위쪽이 이미 보이면 그대로
  window.scrollTo({ top: window.scrollY + rect.top - HEADER_OFFSET, behavior: 'smooth' })
}
</script>

<template>
  <nav v-if="hasNext || hasPrev" ref="nav" class="d-flex justify-content-center gap-2 mt-3">
    <button class="btn btn-outline-secondary btn-sm" :disabled="!hasPrev" @click="go(page - 1)">이전</button>
    <span class="align-self-center small">{{ page }} 쪽</span>
    <button class="btn btn-outline-secondary btn-sm" :disabled="!hasNext" @click="go(page + 1)">다음</button>
  </nav>
</template>
