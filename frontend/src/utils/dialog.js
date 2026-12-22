// 브라우저 기본 창(confirm·alert) 대신 쓰는 앱 대화상자. 화면은 App.vue 의 AppDialog 가 그림.
// askConfirm → Promise<boolean>, showAlert → Promise<void>
import { reactive } from 'vue'

const DEFAULTS = { kind: 'confirm', title: '', message: '', okText: '확인', cancelText: '취소', danger: false }
export const dialog = reactive({ open: false, ...DEFAULTS, resolve: null })

function openDialog(options) {
  return new Promise((resolve) => {
    if (dialog.resolve) dialog.resolve(false) // 앞의 대화상자가 열려 있으면 취소로 닫음
    Object.assign(dialog, DEFAULTS, options, { open: true, resolve })
  })
}

// danger: 지우기·나가기처럼 되돌리기 어려운 일이면 확인 버튼을 빨간색으로
export const askConfirm = (message, options = {}) => openDialog({ ...options, kind: 'confirm', message })
export const showAlert = (message, options = {}) => openDialog({ ...options, kind: 'alert', message }).then(() => {})

export function closeDialog(result) {
  const resolve = dialog.resolve
  dialog.open = false
  dialog.resolve = null
  resolve?.(dialog.kind === 'alert' ? undefined : result)
}
