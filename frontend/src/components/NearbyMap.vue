<script setup>
// 판매처와 (현재 위치로 찾았으면) 내 위치를 카카오맵에 표시. 지도를 못 불러오면 안내만 하고 목록은 그대로 씀
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { loadKakaoMap } from '@/utils/kakaoMap'

const props = defineProps({
  center: { type: Object, default: null }, // 내 위치 { lat, lng }. 지역으로 찾으면 null
  places: { type: Array, required: true }, // 추천 결과 (latitude, longitude, id, name)
  selected: { type: Number, default: null },
})
const SINGLE_LEVEL = 4 // 판매처가 하나뿐일 때의 확대 단계 (그대로 맞추면 너무 크게 확대됨)
const emit = defineEmits(['select', 'fail'])
const box = ref(null)
const failed = ref(false)
let maps = null
let map = null
let shown = [] // 지도에 올린 것들 (다시 그릴 때 지움)
let markers = new Map() // 판매처 id → 마커
let alive = true
let fit = () => {} // 핀과 내 위치가 모두 보이게 맞춤

const located = () => props.places.filter((place) => place.latitude != null && place.longitude != null)

function draw() {
  if (!map) return
  shown.forEach((item) => item.setMap(null))
  markers = new Map()
  shown = []
  const here = props.center && new maps.LatLng(props.center.lat, props.center.lng)
  const bounds = new maps.LatLngBounds()
  if (here) {
    bounds.extend(here)
    const dot = document.createElement('div') // 지도를 줄여도 크기가 그대로인 점
    dot.className = 'my-spot'
    shown.push(new maps.CustomOverlay({ map, position: here, content: dot, xAnchor: 0.5, yAnchor: 0.5, zIndex: 2 }))
  }
  for (const place of located()) {
    const position = new maps.LatLng(place.latitude, place.longitude)
    const marker = new maps.Marker({ map, position, title: place.name, clickable: true })
    maps.event.addListener(marker, 'click', () => emit('select', place.id))
    markers.set(place.id, marker)
    shown.push(marker)
    bounds.extend(position)
  }
  fit = () => {
    if (!here && markers.size === 1) {
      map.setLevel(SINGLE_LEVEL)
      map.setCenter([...markers.values()][0].getPosition())
    } else if (markers.size) map.setBounds(bounds, 50, 30, 20, 30) // 핀 머리가 잘리지 않게 위쪽을 더 비움
    else if (here) map.setCenter(here)
  }
  fit()
}

// 휴대폰을 돌리는 등 지도 폭이 바뀌면 다시 맞춤
function onResize() {
  map?.relayout()
  fit()
}

function focus(id) {
  markers.forEach((marker, key) => marker.setZIndex(key === id ? 1 : 0))
  if (markers.has(id)) map.panTo(markers.get(id).getPosition())
}

onMounted(async () => {
  window.addEventListener('resize', onResize)
  try {
    maps = await loadKakaoMap()
    if (!alive) return
    const [first] = located()
    const start = props.center ?? { lat: first.latitude, lng: first.longitude } // 바로 draw 에서 다시 맞춤
    map = new maps.Map(box.value, { center: new maps.LatLng(start.lat, start.lng), level: 6 })
    draw()
  } catch {
    failed.value = true
    if (alive) emit('fail')
  }
})
onBeforeUnmount(() => {
  alive = false
  window.removeEventListener('resize', onResize)
})
watch(() => [props.center, props.places], draw)
watch(() => props.selected, focus)
</script>

<template>
  <p v-if="failed" class="small text-secondary" data-test="map-failed">지도를 불러오지 못했어요. 아래 목록에서 확인해 주세요.</p>
  <div v-else class="mb-3">
    <div ref="box" class="map" role="region" :aria-label="center ? '내 위치와 판매처 지도' : '판매처 지도'"></div>
    <p class="small text-secondary mt-1 mb-0"><template v-if="center">빨간 점이 내 위치예요. </template>핀을 누르면 목록에서 찾아 줘요.</p>
  </div>
</template>

<style scoped>
.map { height: 320px; border-radius: var(--moi-radius); border: 1px solid var(--moi-border); overflow: hidden; }
/* 넓은 화면에서는 목록 왼쪽에 세워 두므로 화면 높이에 맞춰 키움 (NearbyView 의 map-layout) */
@media (min-width: 992px) { .map { height: clamp(320px, 100vh - 150px, 560px); } }
/* 카카오맵이 넣는 요소라 :deep 으로 */
.map :deep(.my-spot) {
  width: 16px; height: 16px; border-radius: 50%; background: var(--moi-negative);
  border: 3px solid #fff; box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.25);
}
</style>
