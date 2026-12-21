<script setup>
// 모임 글의 AI 관련도 표시 (글을 막지 않으므로 '낮음'은 빨강 대신 주황: 막힘처럼 보이지 않게)
defineProps({ relevance: String, label: String })
const CLASS = { related: 'text-bg-success', unrelated: 'text-bg-warning', unknown: 'text-bg-secondary' }
</script>

<template>
  <span class="badge" :class="CLASS[relevance]">AI · {{ label }}</span>
</template>
