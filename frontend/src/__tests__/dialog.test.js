import { describe, expect, it } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import AppDialog from '@/components/AppDialog.vue'
import { askConfirm, showAlert } from '@/utils/dialog'

// 브라우저 기본 창 대신 쓰는 앱 대화상자 (12/22 화면 점검 8)
describe('앱 대화상자', () => {
  it('확인·취소·Esc 로 답을 돌려주고 닫힘', async () => {
    const w = mount(AppDialog, { attachTo: document.body })

    let answer = askConfirm('글을 삭제할까요?', { okText: '삭제', danger: true })
    await flushPromises()
    expect(w.get('[data-test=app-dialog]').text()).toContain('글을 삭제할까요?')
    expect(w.get('[data-test=dialog-ok]').text()).toBe('삭제')
    expect(w.get('[data-test=dialog-ok]').classes()).toContain('btn-danger')
    expect(document.activeElement).toBe(w.get('[data-test=dialog-ok]').element) // 열리면 확인 버튼에 초점
    await w.get('[data-test=dialog-ok]').trigger('click')
    expect(await answer).toBe(true)
    expect(w.find('[data-test=app-dialog]').exists()).toBe(false)

    answer = askConfirm('나갈까요?')
    await flushPromises()
    await w.get('[data-test=dialog-cancel]').trigger('click')
    expect(await answer).toBe(false)

    answer = askConfirm('지울까요?')
    await flushPromises()
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    expect(await answer).toBe(false)
    w.unmount()
  })

  it('알림은 확인 버튼만 있음', async () => {
    const w = mount(AppDialog, { attachTo: document.body })
    const done = showAlert('삭제하지 못했어요.')
    await flushPromises()
    expect(w.find('[data-test=dialog-cancel]').exists()).toBe(false)
    await w.get('[data-test=dialog-ok]').trigger('click')
    await expect(done).resolves.toBeUndefined()
    w.unmount()
  })
})
