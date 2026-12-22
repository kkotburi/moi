<script setup>
// 원형 아바타: 프로필 사진이 있으면 사진, 없으면 대표색 바탕의 사람 실루엣
import { computed } from 'vue'

const props = defineProps({
  user: { type: Object, required: true },
  size: { type: Number, default: 32 },
})
const name = computed(() => props.user.nickname || props.user.username || '?')
</script>

<template>
  <img v-if="user.avatar" :src="user.avatar" :alt="`${name} 프로필 사진`" class="user-avatar user-photo"
       :style="{ width: `${size}px`, height: `${size}px` }" data-test="avatar-photo" />
  <svg v-else class="user-avatar" :width="size" :height="size" viewBox="0 0 44 44" aria-hidden="true" data-test="avatar-default">
    <circle cx="22" cy="17" r="8" />
    <path d="M6 44c0-11 7-16 16-16s16 5 16 16z" />
  </svg>
</template>

<style scoped>
.user-avatar { border-radius: 50%; flex-shrink: 0; background: var(--moi-aqua); fill: #fff; }
.user-photo { object-fit: cover; background: var(--moi-well); }
</style>
