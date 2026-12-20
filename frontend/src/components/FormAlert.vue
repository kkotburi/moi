<script setup>
// 양식 아래에 보여 주는 오류 알림 (브라우저 말풍선·alert 창 대신)
defineProps({ message: { type: String, default: '' } })
</script>

<template>
  <div v-if="message" class="alert alert-danger small py-2" role="alert" data-test="form-alert">{{ message }}</div>
</template>
