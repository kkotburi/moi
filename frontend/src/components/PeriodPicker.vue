<script setup>
// 기간(시작일~종료일) 선택. v-model:start, v-model:end
import { addDays, firstDayOfMonth, today } from '@/utils/format'

const start = defineModel('start', { type: String, required: true })
const end = defineModel('end', { type: String, required: true })

function preset(kind) {
  const t = today()
  if (kind === 'month') {
    start.value = firstDayOfMonth()
    end.value = t
  } else if (kind === 'last30') {
    start.value = addDays(t, -29)
    end.value = t
  } else if (kind === 'lastMonth') {
    const d = new Date()
    const first = new Date(d.getFullYear(), d.getMonth() - 1, 1)
    const last = new Date(d.getFullYear(), d.getMonth(), 0)
    const pad = (n) => String(n).padStart(2, '0')
    start.value = `${first.getFullYear()}-${pad(first.getMonth() + 1)}-01`
    end.value = `${last.getFullYear()}-${pad(last.getMonth() + 1)}-${pad(last.getDate())}`
  }
}
</script>

<template>
  <div class="d-flex flex-wrap align-items-center gap-2">
    <!-- 시작일은 종료일보다 뒤로, 종료일은 시작일보다 앞으로 고를 수 없음 -->
    <input v-model="start" type="date" :max="end" class="form-control form-control-sm w-auto" aria-label="시작일" />
    <span>~</span>
    <input v-model="end" type="date" :min="start" class="form-control form-control-sm w-auto" aria-label="종료일" />
    <div class="btn-group btn-group-sm">
      <button type="button" class="btn btn-outline-secondary" @click="preset('month')">이번 달</button>
      <button type="button" class="btn btn-outline-secondary" @click="preset('lastMonth')">지난달</button>
      <button type="button" class="btn btn-outline-secondary" @click="preset('last30')">최근 30일</button>
    </div>
  </div>
</template>
