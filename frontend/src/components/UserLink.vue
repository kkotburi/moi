<script setup>
defineProps({ user: { type: Object, required: true } })
</script>

<template>
  <RouterLink :to="{ name: 'profile', params: { username: user.username } }" class="text-decoration-none">
    {{ user.nickname || user.username }}
  </RouterLink>
</template>
