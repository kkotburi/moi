import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import PostImagePicker from '@/components/PostImagePicker.vue'
import PostImageGallery from '@/components/PostImageGallery.vue'

const post = vi.fn()
const patch = vi.fn()
vi.mock('@/api/client', () => ({ default: { post: (...a) => post(...a), patch: (...a) => patch(...a), get: vi.fn(), delete: vi.fn() } }))
const { createChallengePost, updateChallengePost } = await import('@/api/challenges')

const photo = (name = 'a.jpg', type = 'image/jpeg', size = 1000) => {
  const file = new File(['x'], name, { type })
  Object.defineProperty(file, 'size', { value: size })
  return file
}

async function pick(w, files) {
  const input = w.find('[data-test=image-input]')
  Object.defineProperty(input.element, 'files', { value: files, configurable: true })
  await input.trigger('change')
}

describe('게시글 사진 보내기', () => {
  beforeEach(() => { post.mockReset(); patch.mockReset() })

  it('사진이 없으면 지금처럼 JSON, 있으면 multipart(images 여러 개)로 보냄', () => {
    createChallengePost(7, { title: 't', content: 'c', images: [] })
    expect(post).toHaveBeenLastCalledWith('/challenges/7/posts/', { title: 't', content: 'c' })
    const a = photo('a.jpg'); const b = photo('b.png', 'image/png')
    createChallengePost(7, { title: 't', content: 'c', images: [a, b] })
    const body = post.mock.calls.at(-1)[1]
    expect(body).toBeInstanceOf(FormData)
    expect(body.get('title')).toBe('t')
    expect(body.getAll('images')).toHaveLength(2)
  })

  it('수정할 때 지울 사진 번호도 함께 보냄', () => {
    updateChallengePost(7, 3, { title: 't', content: 'c', images: [], remove_images: [11, 12] })
    const body = patch.mock.calls.at(-1)[1]
    expect(patch.mock.calls.at(-1)[0]).toBe('/challenges/7/posts/3/')
    expect(body.getAll('remove_images')).toEqual(['11', '12'])
  })
})

describe('사진 고르기', () => {
  beforeEach(() => {
    URL.createObjectURL = vi.fn((f) => `blob:${f.name}`)
    URL.revokeObjectURL = vi.fn()
  })
  afterEach(() => vi.restoreAllMocks())

  it('미리보기를 보여 주고, 형식·용량이 맞지 않는 사진은 빼고 알려 줌', async () => {
    const w = mount(PostImagePicker, { props: { modelValue: [], 'onUpdate:modelValue': (v) => w.setProps({ modelValue: v }) } })
    await pick(w, [photo('ok.jpg'), photo('doc.gif', 'image/gif'), photo('big.jpg', 'image/jpeg', 6 * 1024 * 1024)])
    expect(w.props('modelValue').map((f) => f.name)).toEqual(['ok.jpg'])
    expect(w.findAll('[data-test=image-preview]')).toHaveLength(1)
    expect(w.find('[data-test=image-message]').text()).toContain('doc.gif')
    expect(w.find('[data-test=image-message]').text()).toContain('5MB')
    expect(w.text()).toContain('1/10')
    await w.find('[aria-label="사진 빼기"]').trigger('click')
    expect(w.props('modelValue')).toEqual([])
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:ok.jpg')
  })

  it('이미 올린 사진까지 합쳐 10장을 넘으면 넘는 만큼 빼고, 기존 사진은 지울 목록에 넣음', async () => {
    const existing = Array.from({ length: 8 }, (_, i) => ({ id: i + 1, url: `/media/${i}.jpg` }))
    const w = mount(PostImagePicker, {
      props: {
        existing, modelValue: [], removed: [],
        'onUpdate:modelValue': (v) => w.setProps({ modelValue: v }),
        'onUpdate:removed': (v) => w.setProps({ removed: v }),
      },
    })
    await pick(w, [photo('1.jpg'), photo('2.jpg'), photo('3.jpg')])
    expect(w.props('modelValue')).toHaveLength(2)
    expect(w.find('[data-test=image-message]').text()).toContain('10장까지')
    expect(w.find('[data-test=image-input]').attributes('disabled')).toBeDefined()
    await w.findAll('[aria-label="사진 빼기"]')[0].trigger('click')   // 기존 사진 1번
    expect(w.props('removed')).toEqual([1])
    expect(w.text()).toContain('9/10')
  })
})

describe('사진 보기', () => {
  it('누르면 크게 보고, 화살표로 넘기고, Esc로 닫음', async () => {
    const images = [{ id: 1, url: '/a.jpg' }, { id: 2, url: '/b.jpg' }, { id: 3, url: '/c.jpg' }]
    const w = mount(PostImageGallery, { props: { images }, attachTo: document.body })
    expect(w.findAll('.tile')).toHaveLength(3)
    await w.findAll('.tile')[2].trigger('click')
    const viewer = () => document.querySelector('[data-test=image-viewer]')
    expect(viewer().querySelector('img').getAttribute('src')).toBe('/c.jpg')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight' }))
    await flushPromises()
    expect(viewer().querySelector('img').getAttribute('src')).toBe('/a.jpg')   // 끝에서 처음으로
    expect(viewer().textContent).toContain('1 / 3')
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(viewer()).toBeNull()
    w.unmount()
  })

  it('사진이 없으면 아무것도 그리지 않음', () => {
    expect(mount(PostImageGallery, { props: { images: [] } }).find('[data-test=post-images]').exists()).toBe(false)
  })
})
