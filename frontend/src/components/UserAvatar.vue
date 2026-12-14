<script setup>
// 닉네임 첫 글자로 만드는 원형 아바타 (이름마다 같은 색)
import { computed } from 'vue'

const props = defineProps({
  user: { type: Object, required: true },
  size: { type: Number, default: 32 },
})
const COLORS = ['#1f5eff', '#0b1f3a', '#0a9b6c', '#7c3aed', '#c27c0e', '#0e7490', '#be185d']
const name = computed(() => props.user.nickname || props.user.username || '?')
const color = computed(() => COLORS[[...name.value].reduce((sum, ch) => sum + ch.charCodeAt(0), 0) % COLORS.length])
</script>

<template>
  <span class="user-avatar" :style="{ width: `${size}px`, height: `${size}px`, background: color, fontSize: `${size * 0.42}px` }">
    {{ name.slice(0, 1) }}
  </span>
</template>

<style scoped>
.user-avatar {
  border-radius: 50%; color: #fff; font-weight: 700; flex-shrink: 0;
  display: inline-flex; align-items: center; justify-content: center;
}
</style>
