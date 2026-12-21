<script setup>
// 내 위치와 판매처를 카카오맵에 표시. 지도를 못 불러오면 안내만 하고 목록은 그대로 씀
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { loadKakaoMap } from '@/utils/kakaoMap'

const props = defineProps({
  center: { type: Object, required: true }, // { lat, lng }
  places: { type: Array, required: true }, // 추천 결과 (latitude, longitude, id, name)
  selected: { type: Number, default: null },
})
const emit = defineEmits(['select'])
const box = ref(null)
const failed = ref(false)
let maps = null
let map = null
let shown = [] // 지도에 올린 것들 (다시 그릴 때 지움)
let markers = new Map() // 판매처 id → 마커
let alive = true

function draw() {
  if (!map) return
  shown.forEach((item) => item.setMap(null))
  markers = new Map()
  const here = new maps.LatLng(props.center.lat, props.center.lng)
  const bounds = new maps.LatLngBounds()
  bounds.extend(here)
  shown = [new maps.Circle({
    map, center: here, radius: 60, strokeWeight: 3, strokeColor: '#ffffff', fillColor: '#e5484d', fillOpacity: 0.9,
  })]
  for (const place of props.places) {
    if (place.latitude === null || place.longitude === null) continue
    const position = new maps.LatLng(place.latitude, place.longitude)
    const marker = new maps.Marker({ map, position, title: place.name, clickable: true })
    maps.event.addListener(marker, 'click', () => emit('select', place.id))
    markers.set(place.id, marker)
    shown.push(marker)
    bounds.extend(position)
  }
  if (markers.size) map.setBounds(bounds)
  else map.setCenter(here)
}

function focus(id) {
  markers.forEach((marker, key) => marker.setZIndex(key === id ? 1 : 0))
  if (markers.has(id)) map.panTo(markers.get(id).getPosition())
}

onMounted(async () => {
  try {
    maps = await loadKakaoMap()
    if (!alive) return
    map = new maps.Map(box.value, { center: new maps.LatLng(props.center.lat, props.center.lng), level: 6 })
    draw()
  } catch { failed.value = true }
})
onBeforeUnmount(() => { alive = false })
watch(() => [props.center, props.places], draw)
watch(() => props.selected, focus)
</script>

<template>
  <p v-if="failed" class="small text-secondary" data-test="map-failed">지도를 불러오지 못했어요. 아래 목록에서 확인해 주세요.</p>
  <div v-else class="mb-3">
    <div ref="box" class="map" role="region" aria-label="내 위치와 판매처 지도"></div>
    <p class="small text-secondary mt-1 mb-0">빨간 점이 내 위치예요. 핀을 누르면 목록에서 찾아 줘요.</p>
  </div>
</template>

<style scoped>
.map { height: 320px; border-radius: var(--moi-radius); border: 1px solid var(--moi-border); overflow: hidden; }
</style>
