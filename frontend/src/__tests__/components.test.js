import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import LoadState from '@/components/LoadState.vue'
import ChallengeCard from '@/components/ChallengeCard.vue'
import CommentSection from '@/components/CommentSection.vue'

const RouterLinkStub = { props: ['to'], template: '<a><slot /></a>' }

describe('LoadState', () => {
  it('처음 불러오는 중이면 스피너만', () => {
    const w = mount(LoadState, { props: { loading: true }, slots: { default: '<p>내용</p>' } })
    expect(w.text()).toContain('불러오는 중')
    expect(w.text()).not.toContain('내용')
  })

  it('실패하면 메시지와 다시 시도', async () => {
    const w = mount(LoadState, { props: { error: '서버에 연결하지 못했어요.' } })
    expect(w.text()).toContain('서버에 연결하지 못했어요.')
    await w.find('button').trigger('click')
    expect(w.emitted('retry')).toHaveLength(1)
  })

  it('다시 불러올 때는 내용을 흐리게 유지', async () => {
    const w = mount(LoadState, { props: { loading: false }, slots: { default: '<p>내용</p>' } })
    await w.setProps({ loading: true })
    expect(w.text()).toContain('내용')
    expect(w.find('.reloading').exists()).toBe(true)
  })
})

describe('ChallengeCard', () => {
  const base = {
    id: 1, title: '카페 줄이기', what: '카페', category_name: '카페·간식', status: 'ongoing',
    start_on: '2026-12-01', end_on: '2026-12-14', duration_days: 14, target_amount: 30000, target_text: '',
    member_count: 3, max_members: 10, like_count: 2, post_count: 1, is_recruiting: true, is_member: false,
  }
  const render = (challenge) => mount(ChallengeCard, { props: { challenge }, global: { stubs: { RouterLink: RouterLinkStub } } })

  it('목표 금액과 정원 표시', () => {
    const text = render(base).text()
    expect(text).toContain('30,000원')
    expect(text).toContain('3/10')
    expect(text).not.toContain('모집 마감')
  })

  it('정원이 차면 모집 마감', () => {
    expect(render({ ...base, member_count: 10 }).text()).toContain('모집 마감')
  })

  it('끝난 챌린지는 참여 중·모집 마감 대신 참여했는지만', () => {
    const text = render({ ...base, status: 'ended', is_member: true, member_count: 10 }).text()
    expect(text).toContain('참여했어요')
    expect(text).not.toContain('참여 중')
    expect(text).not.toContain('모집 마감')
  })
})

describe('CommentSection', () => {
  const render = (onSubmit) => {
    setActivePinia(createPinia())
    localStorage.setItem('moi-token', 'abc') // 로그인한 상태로 입력칸 보이기
    return mount(CommentSection, {
      props: { comments: [], onSubmit },
      global: { stubs: { RouterLink: RouterLinkStub, UserAvatar: true, UserLink: true } },
    })
  }

  it('등록에 실패하면 쓴 내용을 남김', async () => {
    const w = render(vi.fn().mockResolvedValue(false))
    await w.find('input').setValue('응원해요')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(w.find('input').element.value).toBe('응원해요')
  })

  it('등록하면 비우고, 보내는 동안 다시 보내지 않음', async () => {
    let finish
    const onSubmit = vi.fn(() => new Promise((r) => { finish = r }))
    const w = render(onSubmit)
    await w.find('input').setValue('응원해요')
    await w.find('form').trigger('submit')
    await w.find('form').trigger('submit')
    expect(onSubmit).toHaveBeenCalledTimes(1)
    expect(onSubmit).toHaveBeenCalledWith('응원해요')
    finish(true)
    await flushPromises()
    expect(w.find('input').element.value).toBe('')
  })
})
