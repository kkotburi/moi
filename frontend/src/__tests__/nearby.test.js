import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { reactive } from 'vue'

const route = reactive({ query: {} })
const replace = vi.fn(({ query }) => { route.query = query })
vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ replace }) }))
vi.mock('@/api/prices', () => ({
  fetchShopFilters: vi.fn(), fetchProducts: vi.fn(), fetchMenuOptions: vi.fn(), fetchProductOffers: vi.fn(), fetchShopOffers: vi.fn(),
}))
const api = await import('@/api/prices')
const { loadKakaoMap } = await import('@/utils/kakaoMap')
const { default: NearbyView } = await import('@/views/NearbyView.vue')

const GUMI = { sido: '경상북도', sigungu: '구미시' }
const answer = (results, extra = {}) => ({ data: {
  query: { product_name: '생수 2L' }, count: results.length, excluded_by_price: 0, notice: '', surveyed_on: '2020-01-03', results, ...extra,
} })
const mart = { id: 1, distance_km: null, name: '싼마트', store_type_display: '대형마트', address: '구미', price: 900, saving: null, reason: '가장 싸요.' }

async function render(query = {}) {
  route.query = query
  const w = mount(NearbyView)
  await flushPromises()
  return w
}
enableAutoUnmount(afterEach)
afterEach(() => { vi.unstubAllGlobals(); vi.unstubAllEnvs() })
beforeEach(() => {
  vi.clearAllMocks()
  vi.stubEnv('VITE_KAKAO_MAP_KEY', '') // 개발하는 PC 의 .env 에 키가 있어도 결과가 같게
  localStorage.clear()
  api.fetchShopFilters.mockResolvedValue({ data: { sido: ['경상북도', '대구광역시'], sigungu: ['구미시'], business_type: ['한식'] } })
  api.fetchMenuOptions.mockResolvedValue({ data: [{ name: '김치찌개', shop_count: 4 }] })
  api.fetchProductOffers.mockResolvedValue(answer([mart]))
  api.fetchShopOffers.mockResolvedValue(answer([]))
})

it('지역과 상품을 모두 골라야 불러오고, 고른 지역은 다음에도 씀', async () => {
  let w = await render({ product: '5' })
  expect(w.get('[data-test=guide]').text()).toContain('시·도')
  expect(api.fetchProductOffers).not.toHaveBeenCalled()
  await w.get('[data-test=sido]').setValue('경상북도')
  await flushPromises()
  await w.get('[data-test=sigungu]').setValue('구미시')
  await flushPromises()
  expect(api.fetchProductOffers).toHaveBeenLastCalledWith({ ...GUMI, product: '5' })
  expect(w.findAll('[data-test=result]')).toHaveLength(1)
  expect(w.find('[data-test=old]').exists()).toBe(true) // 30일 지난 조사
  expect(w.get('[data-test=few]').text()).toContain('참가격')
  w.unmount()
  w = await render({ product: '7' })
  expect(api.fetchProductOffers).toHaveBeenLastCalledWith({ ...GUMI, product: '7' })
})

it('내가 낸 금액은 요청에만 쓰고 주소에 남기지 않으며, 싼 곳이 없으면 빼고 볼 수 있음', async () => {
  const w = await render({ ...GUMI, product: '5' })
  api.fetchProductOffers.mockResolvedValue(answer([], { excluded_by_price: 3 }))
  await w.get('[data-test=my-price]').setValue('800')
  await flushPromises()
  expect(api.fetchProductOffers).toHaveBeenLastCalledWith({ ...GUMI, product: '5', my_price: 800 })
  expect(JSON.stringify(route.query)).not.toContain('800')
  expect(w.text()).toContain('싼 곳이 없어요')
  await w.get('[data-test=clear-price]').trigger('click')
  await flushPromises()
  expect(api.fetchProductOffers).toHaveBeenLastCalledWith({ ...GUMI, product: '5' })
})

it('상품을 검색해서 고름', async () => {
  api.fetchProducts.mockResolvedValue({ data: { results: [{ id: 9, name: '라면', kind_name: '라면' }] } })
  const w = await render(GUMI)
  await w.get('[data-test=product]').setValue('라면')
  await w.get('form').trigger('submit')
  await flushPromises()
  await w.get('[data-test=products] button').trigger('click')
  await flushPromises()
  expect(api.fetchProductOffers).toHaveBeenLastCalledWith({ ...GUMI, product: '9' })
})

it('오른쪽 검색 버튼이 생필품·외식 입력칸을 모두 검색함', async () => {
  api.fetchProducts.mockResolvedValue({ data: { results: [] } })
  route.query = GUMI
  const w = mount(NearbyView, { attachTo: document.body }) // 버튼이 form 밖에 있어 문서에 붙여야 이어짐
  await flushPromises()
  await w.get('[data-test=product]').setValue('라면')
  await w.get('[data-test=search]').trigger('click')
  await flushPromises()
  expect(api.fetchProducts).toHaveBeenLastCalledWith({ search: '라면' })
  await w.get('[data-test=tab-shop]').trigger('click')
  await w.get('[data-test=business-type]').setValue('한식')
  await w.get('[data-test=menu]').setValue('비빔밥')
  await w.get('[data-test=search]').trigger('click')
  await flushPromises()
  expect(api.fetchShopOffers).toHaveBeenLastCalledWith({ ...GUMI, business_type: '한식', q: '비빔밥' })
})

it('외식·서비스는 지역에 있는 메뉴를 눌러 비교하고, 참가격 안내는 하지 않음', async () => {
  const w = await render({ ...GUMI, tab: 'shop', business_type: '한식' })
  expect(api.fetchShopOffers).not.toHaveBeenCalled()
  await w.get('[data-test=menu-options] button').trigger('click')
  await flushPromises()
  expect(api.fetchShopOffers).toHaveBeenLastCalledWith({ ...GUMI, business_type: '한식', q: '김치찌개' })
  expect(w.text()).toContain('위의 메뉴에서 골라 보세요')
  expect(w.get('[data-test=few]').text()).not.toContain('참가격')
})

// ---------------------------------------------------------------- 현재 위치
const HERE = { lat: 36.12, lng: 128.344 }
const useGps = (answerGps) => vi.stubGlobal('navigator', { geolocation: { getCurrentPosition: vi.fn(answerGps) } })
const gpsOk = (ok) => ok({ coords: { latitude: 36.1195432, longitude: 128.3441234 } })
const nearMart = { ...mart, distance_km: 1.234, latitude: 36.13, longitude: 128.35 }

it('버튼을 눌러야 위치를 묻고, 줄인 좌표만 보내며 주소·저장소에 남기지 않음', async () => {
  useGps(gpsOk)
  api.fetchProductOffers.mockResolvedValue(answer([nearMart], { excluded_no_location: 200 }))
  const w = await render({ ...GUMI, product: '5' })
  expect(navigator.geolocation.getCurrentPosition).not.toHaveBeenCalled()
  await w.get('[data-test=locate]').trigger('click')
  await flushPromises()
  expect(api.fetchProductOffers).toHaveBeenLastCalledWith({ ...HERE, radius_km: 10, mode: 'balanced', product: '5' })
  expect(JSON.stringify(route.query) + JSON.stringify(localStorage)).not.toContain('36.1')
  expect(w.get('[data-test=result]').text()).toContain('1.2km')
  expect(w.get('[data-test=no-location]').text()).toContain('200곳')
  await w.get('[data-test=mode]').setValue('nearest')
  await w.get('[data-test=wider]').trigger('click')
  await flushPromises()
  expect(api.fetchProductOffers).toHaveBeenLastCalledWith({ ...HERE, radius_km: 20, mode: 'nearest', product: '5' })
  await w.get('[data-test=use-region]').trigger('click')
  await flushPromises()
  expect(api.fetchProductOffers).toHaveBeenLastCalledWith({ ...GUMI, product: '5' })
})

it('위치를 거부하거나 쓸 수 없거나 국외면 안내하고 지역 검색은 그대로', async () => {
  for (const [gps, message] of [
    [(ok, fail) => fail({ code: 1 }), '권한'], [(ok, fail) => fail({ code: 3 }), '찾지 못했어요'],
    [(ok) => ok({ coords: { latitude: 48.8, longitude: 2.3 } }), '국내'],
  ]) {
    useGps(gps)
    const w = await render({ ...GUMI, product: '5' })
    await w.get('[data-test=locate]').trigger('click')
    expect(w.get('[data-test=location-error]').text()).toContain(message)
    expect(w.findAll('[data-test=result]')).toHaveLength(1)
    w.unmount()
  }
  vi.stubGlobal('navigator', {})
  const w = await render({ ...GUMI, product: '5' })
  await w.get('[data-test=locate]').trigger('click')
  expect(w.get('[data-test=location-error]').text()).toContain('브라우저')
})

it('외식·서비스는 업소 좌표가 있을 때만 현재 위치를 쓸 수 있음', async () => {
  const w = await render({ ...GUMI, tab: 'shop' })
  expect(w.find('[data-test=locate]').exists()).toBe(false)
  w.unmount()
  api.fetchShopFilters.mockResolvedValue({ data: { sido: [], sigungu: [], business_type: [], has_location: true } })
  const ready = await render({ ...GUMI, tab: 'shop' })
  expect(ready.find('[data-test=locate]').exists()).toBe(true)
})

it('지도 키가 있으면 핀과 목록이 이어지고, 지도를 못 받아도 목록은 보임', async () => {
  vi.stubEnv('VITE_KAKAO_MAP_KEY', 'test')
  useGps(gpsOk)
  api.fetchProductOffers.mockResolvedValue(answer([nearMart, { ...nearMart, id: 2 }]))
  const clicks = []
  class Thing { constructor(o) { Object.assign(this, o) } setMap() {} setZIndex() {} getPosition() { return 'p' } extend() {} setBounds() {} setCenter() {} }
  const panTo = vi.fn()
  const maps = {
    load: (done) => done(), LatLng: Thing, LatLngBounds: Thing, CustomOverlay: Thing, Marker: Thing,
    Map: class extends Thing { panTo = panTo },
    event: { addListener: (marker, type, fn) => clicks.push(fn) },
  }
  const append = vi.spyOn(document.head, 'append').mockImplementationOnce((script) => script.onerror())
  Element.prototype.scrollIntoView = vi.fn()

  let w = await render({ product: '5' })
  await w.get('[data-test=locate]').trigger('click')
  await flushPromises()
  expect(w.find('[data-test=map-failed]').exists()).toBe(true)
  expect(w.text()).not.toContain('지도에서 보기')
  expect(w.find('.map-layout').exists()).toBe(false) // 지도 자리를 비워 두지 않게
  expect(w.findAll('[data-test=result]')).toHaveLength(2)
  w.unmount()

  append.mockImplementationOnce((script) => { vi.stubGlobal('kakao', { maps }); script.onload() })
  w = await render({ product: '5' })
  await w.get('[data-test=locate]').trigger('click')
  await flushPromises()
  expect(clicks).toHaveLength(2)
  clicks[1]()
  await flushPromises()
  expect(w.findAll('[data-test=result]')[1].classes()).toContain('border-primary')
  expect(w.find('.map-layout .map-pane').exists()).toBe(true)
  Element.prototype.scrollIntoView.mockClear()
  await w.findAll('[data-test=result]')[0].get('button').trigger('click')
  expect(Element.prototype.scrollIntoView.mock.contexts[0]).toBe(w.get('.map-pane').element) // 화면 밖의 지도로 이동
  expect(w.findAll('[data-test=result]')[0].classes()).toContain('border-primary')
  expect(panTo).toHaveBeenCalledTimes(2)
  append.mockRestore()
})

it('지역으로 찾아도 좌표가 있는 곳은 지도에 나오고, 내 위치 점은 없음', async () => {
  vi.stubEnv('VITE_KAKAO_MAP_KEY', 'test')
  const made = { Marker: 0, CustomOverlay: 0 }
  const setBounds = vi.fn()
  const setLevel = vi.fn()
  class Thing { setMap() {} getPosition() { return 'p' } extend() {} }
  const maps = {
    load: (done) => done(), LatLng: Thing, LatLngBounds: Thing,
    Marker: class extends Thing { constructor() { super(); made.Marker += 1 } },
    CustomOverlay: class extends Thing { constructor() { super(); made.CustomOverlay += 1 } },
    Map: class { setBounds = setBounds; setLevel = setLevel; setCenter() {} },
    event: { addListener() {} },
  }
  vi.stubGlobal('kakao', { maps })
  const append = vi.spyOn(document.head, 'append').mockImplementation((script) => script.onload())
  Object.assign(await loadKakaoMap(), maps) // SDK 는 한 번만 받으므로 앞 테스트가 받아 둔 것도 바꿈

  // 좌표가 있는 곳이 없으면 지도도 없음
  const noSpot = { ...mart, id: 3, latitude: null, longitude: null }
  api.fetchProductOffers.mockResolvedValue(answer([noSpot]))
  let w = await render({ ...GUMI, product: '5' })
  expect(w.find('.map-pane').exists()).toBe(false)
  w.unmount()

  const spot = { ...nearMart, distance_km: null }
  api.fetchProductOffers.mockResolvedValue(answer([spot, { ...spot, id: 2 }, noSpot]))
  w = await render({ ...GUMI, product: '5' })
  expect(made).toEqual({ Marker: 2, CustomOverlay: 0 })
  expect(setBounds).toHaveBeenCalledTimes(1)
  expect(w.get('.map-pane').text()).not.toContain('내 위치')
  expect(w.findAll('[data-test=result]').map((r) => r.text().includes('지도에서 보기'))).toEqual([true, true, false])
  w.unmount()

  // 한 곳뿐이면 지나치게 확대하지 않음
  api.fetchProductOffers.mockResolvedValue(answer([spot]))
  await render({ ...GUMI, product: '5' })
  expect(setLevel).toHaveBeenCalledTimes(1)
  expect(setBounds).toHaveBeenCalledTimes(1)
  append.mockRestore()
})
