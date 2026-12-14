<script setup>
// 모임 글의 AI 관련성 판단 표시
defineProps({ relevance: String, label: String })
const CLASS = { related: 'text-bg-success', unrelated: 'text-bg-danger', unknown: 'text-bg-secondary' }
</script>

<template>
  <span class="badge" :class="CLASS[relevance]">AI · {{ label }}</span>
</template>
