<script setup>
// 소비 MBTI 유형 캐릭터. 그림이 없는 코드면 글자 배지로 대신함
import { computed, ref } from 'vue'
import { characterUrl } from '@/utils/mbti'

const props = defineProps({
  code: { type: String, default: '' },
  name: { type: String, default: '' },
  size: { type: Number, default: 120 },
})
const SMALL = 60 // 이보다 작으면 테두리·월계수를 잘라 내고 동물만 크게 보여 줌
const failed = ref(false)
const src = computed(() => (failed.value ? '' : characterUrl(props.code)))
</script>

<template>
  <span v-if="src && size < SMALL" class="type-character small" :style="{ width: `${size}px`, height: `${size}px` }">
    <img :src="src" :alt="name || code" @error="failed = true" />
  </span>
  <img v-else-if="src" :src="src" :alt="name || code" :width="size" :height="size" class="type-character" @error="failed = true" />
  <span v-else class="type-character fallback" :style="{ width: `${size}px`, height: `${size}px`, fontSize: `${size / 4}px` }"
        role="img" :aria-label="name || code">{{ code }}</span>
</template>

<style scoped>
.type-character { display: inline-block; flex-shrink: 0; border-radius: 50%; }
.small { overflow: hidden; }
.small img { display: block; width: 100%; height: 100%; transform: scale(1.6); transform-origin: 50% 56%; }
.fallback { display: inline-grid; place-items: center; background: var(--moi-primary-soft); color: var(--moi-primary); font-weight: 700; }
</style>
