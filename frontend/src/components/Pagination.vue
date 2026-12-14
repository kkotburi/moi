<script setup>
// DRF PageNumberPagination 응답(count, next, previous)용 이전/다음 버튼
defineProps({ page: Number, hasNext: Boolean, hasPrev: Boolean })
const emit = defineEmits(['change'])
</script>

<template>
  <nav v-if="hasNext || hasPrev" class="d-flex justify-content-center gap-2 mt-3">
    <button class="btn btn-outline-secondary btn-sm" :disabled="!hasPrev" @click="emit('change', page - 1)">이전</button>
    <span class="align-self-center small">{{ page }} 쪽</span>
    <button class="btn btn-outline-secondary btn-sm" :disabled="!hasNext" @click="emit('change', page + 1)">다음</button>
  </nav>
</template>
