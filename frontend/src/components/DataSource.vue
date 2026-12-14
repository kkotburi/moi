<script setup>
defineProps({ sources: { type: Array, required: true } })
</script>

<template>
  <p class="small text-secondary mt-3 mb-0">데이터 출처: {{ sources.join(', ') }}</p>
</template>
