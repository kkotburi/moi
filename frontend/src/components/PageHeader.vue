<script setup>
// 화면 위쪽 제목·설명·버튼 (오른쪽 버튼은 slot)
defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: '' },
})
</script>

<template>
  <header class="page-header">
    <div>
      <h4 class="page-title">{{ title }}</h4>
      <p v-if="subtitle" class="text-secondary mb-0">{{ subtitle }}</p>
    </div>
    <div class="d-flex flex-wrap gap-2"><slot /></div>
  </header>
</template>

<style scoped>
.page-header {
  display: flex; justify-content: space-between; align-items: flex-end; gap: 1rem;
  flex-wrap: wrap; margin: clamp(0.5rem, 3vw, 2.75rem) 0 clamp(1.75rem, 4vw, 3.25rem);
}
.page-title { font-size: clamp(2.1rem, 5vw, 4rem); line-height: 1.25; letter-spacing: -0.03em; margin-bottom: 0.6rem; }
</style>
