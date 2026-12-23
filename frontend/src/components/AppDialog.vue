<script setup>
// utils/dialog.js 의 askConfirm·showAlert 가 여는 대화상자 (앱에 하나만 둠)
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { closeDialog, dialog } from '@/utils/dialog'

const okButton = ref(null)
let returnFocus = null

watch(() => dialog.open, async (open) => {
  if (open) {
    returnFocus = document.activeElement
    await nextTick()
    okButton.value?.focus()
  } else {
    returnFocus?.focus?.()
    returnFocus = null
  }
})

function onKey(event) {
  if (dialog.open && event.key === 'Escape') closeDialog(false)
}
window.addEventListener('keydown', onKey)
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  if (dialog.open) closeDialog(false) // 화면이 바뀌어도 기다리는 쪽이 멈춰 있지 않게
})
</script>

<template>
  <div v-if="dialog.open" class="moi-dialog-backdrop" data-test="app-dialog" @click.self="closeDialog(false)">
    <div class="moi-dialog card shadow" role="dialog" aria-modal="true"
         :aria-labelledby="dialog.title ? 'moi-dialog-title' : undefined" aria-describedby="moi-dialog-message">
      <div class="card-body p-4">
        <h2 v-if="dialog.title" id="moi-dialog-title" class="h6 fw-bold mb-2">{{ dialog.title }}</h2>
        <p id="moi-dialog-message" class="mb-4 moi-dialog-message">{{ dialog.message }}</p>
        <div class="d-flex justify-content-end gap-2">
          <button v-if="dialog.kind === 'confirm'" type="button" class="btn btn-outline-secondary"
                  data-test="dialog-cancel" @click="closeDialog(false)">{{ dialog.cancelText }}</button>
          <button ref="okButton" type="button" class="btn" :class="dialog.danger ? 'btn-danger' : 'btn-moi'"
                  data-test="dialog-ok" @click="closeDialog(true)">{{ dialog.okText }}</button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.moi-dialog-backdrop {
  position: fixed;
  inset: 0;
  z-index: 1080; /* 위에 붙은 메뉴보다 위 */
  background: rgba(15, 23, 42, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 1rem;
}
.moi-dialog { width: 100%; max-width: 420px; border: 0; border-radius: 1rem; }
.moi-dialog-message { white-space: pre-line; line-height: 1.6; } /* 여러 줄 안내(탈퇴 등)를 줄바꿈 그대로 */
</style>
