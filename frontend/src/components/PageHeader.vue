<script setup>
// 화면 위쪽 제목·설명·버튼 (오른쪽 버튼은 slot)
defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: '' },
  icon: { type: String, default: '' },
})
</script>

<template>
  <header class="page-header">
    <div class="d-flex align-items-center gap-3">
      <span v-if="icon" class="stat-icon d-none d-sm-inline-flex"><i class="bi" :class="icon"></i></span>
      <div>
        <h4 class="page-title mb-1">{{ title }}</h4>
        <p v-if="subtitle" class="text-secondary small mb-0">{{ subtitle }}</p>
      </div>
    </div>
    <div class="d-flex gap-2 flex-shrink-0"><slot /></div>
  </header>
</template>

<style scoped>
.page-header {
  display: flex; justify-content: space-between; align-items: center; gap: 1rem;
  flex-wrap: wrap; margin-bottom: 1.5rem;
}
</style>
