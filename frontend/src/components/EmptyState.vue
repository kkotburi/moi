<script setup>
defineProps({
  message: { type: String, required: true },
  icon: { type: String, default: 'bi-inbox' },
})
</script>

<template>
  <div class="empty card">
    <div class="card-body text-center py-5">
      <span class="stat-icon mb-3"><i class="bi" :class="icon"></i></span>
      <p class="text-secondary mb-2">{{ message }}</p>
      <slot />
    </div>
  </div>
</template>
