import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import LoadState from '@/components/LoadState.vue'
import ChallengeCard from '@/components/ChallengeCard.vue'
import CommentSection from '@/components/CommentSection.vue'
import AxisBars from '@/components/AxisBars.vue'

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

  it('목표 횟수 챌린지는 목표 칸에 횟수를 한 번만 표시', () => {
    const w = render({ ...base, target_amount: null, target_count: 3, target_count_unit: 'week', target_text: '일주일에 3회 이하' })
    expect(w.get('[data-test=target-count]').text()).toContain('일주일에 3회 이하')
    expect(w.text().split('일주일에 3회 이하').length).toBe(2)
  })

  it("규칙 챌린지는 '무엇을'과 목표 문구가 같으면 한 번만 표시", () => {
    const text = '카페·간식 하루 1회 이하'
    const w = render({ ...base, what: text, target_text: text, target_amount: null })
    expect(w.text().split(text).length).toBe(2)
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
    sessionStorage.setItem('moi-token', 'abc') // 로그인한 상태로 입력칸 보이기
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

describe('AxisBars', () => {
  const axes = [
    { id: 1, left_letter: 'P', right_letter: 'I', left_label: '계획형', right_label: '즉흥형' },
    { id: 2, left_letter: 'V', right_letter: 'E', left_label: '가성비', right_label: '가심비' },
  ]

  it('축마다 비율과 결과 쪽을 보여준다', () => {
    const w = mount(AxisBars, { props: { axes, scores: { P: 12, I: 6, V: 3, E: 15 }, code: 'PE' } })
    expect(w.text()).toContain('67%')
    expect(w.text()).toContain('83%')
    const on = w.findAll('.side.on').map((s) => s.text())
    expect(on[0]).toContain('계획형')
    expect(on[1]).toContain('가심비')
  })

  it('점수가 같으면 결과 코드의 글자를 따른다', () => {
    const w = mount(AxisBars, { props: { axes: [axes[0]], scores: { P: 9, I: 9 }, code: 'I' } })
    expect(w.find('.side.on').text()).toContain('즉흥형')
  })

  it('반반인 축이 있을 때만 정한 방법을 알려 준다', () => {
    const tie = mount(AxisBars, { props: { axes: [axes[0]], scores: { P: 9, I: 9 }, code: 'I' } })
    expect(tie.find('[data-test=tie-note]').exists()).toBe(true)
    const noTie = mount(AxisBars, { props: { axes, scores: { P: 12, I: 6, V: 3, E: 15 }, code: 'PE' } })
    expect(noTie.find('[data-test=tie-note]').exists()).toBe(false)
  })
})
