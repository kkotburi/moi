<script setup>
import { nextTick, ref, watch } from 'vue'
import { askCoach } from '@/api/coach'
import { errorMessage } from '@/utils/error'
import PageHeader from '@/components/PageHeader.vue'
import { IS_DEV } from '@/utils/dev'

const STORE_KEY = 'moi-coach'
const MAX_LENGTH = 500
const SUGGESTIONS = [
  '이번 달 어디에 돈을 제일 많이 썼어?',
  '나랑 같은 가구보다 많이 쓰는 항목이 뭐야?',
  '구미에서 8천 원 이하로 먹을 수 있는 곳 알려줘',
  '배달비 줄이는 팁 있어?',
  '라면은 어디서 사는 게 제일 싸?',
]

function restore() {
  try {
    return JSON.parse(sessionStorage.getItem(STORE_KEY)) || []
  } catch {
    return []
  }
}

// { role: 'user' | 'assistant', content, steps?, links?, usage?, error? }
const messages = ref(restore())
const input = ref('')
const loading = ref(false)
const listEl = ref(null)

watch(messages, (value) => sessionStorage.setItem(STORE_KEY, JSON.stringify(value)), { deep: true })

async function scrollDown() {
  await nextTick()
  if (listEl.value) listEl.value.scrollTop = listEl.value.scrollHeight
}

function historyForApi() {
  return messages.value
    .filter((m) => !m.error)
    .slice(-6)
    .map((m) => ({ role: m.role, content: m.content }))
}

async function send(text = input.value) {
  const message = text.trim()
  if (!message || loading.value) return
  const history = historyForApi()
  messages.value.push({ role: 'user', content: message })
  input.value = ''
  loading.value = true
  scrollDown()
  try {
    const { data } = await askCoach(message, history)
    messages.value.push({ role: 'assistant', content: data.answer, steps: data.steps, links: data.links, usage: data.usage })
  } catch (e) {
    messages.value.push({ role: 'assistant', content: errorMessage(e), error: true })
  } finally {
    loading.value = false
    scrollDown()
  }
}

function onKeydown(event) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    send()
  }
}

function reset() {
  messages.value = []
}

const sourceLabels = (steps = []) => [...new Set(steps.filter((s) => s.ok).map((s) => s.label))]

scrollDown()
</script>

<template>
  <div class="coach mx-auto">
    <PageHeader title="AI 소비 코치" icon="bi-chat-dots" subtitle="내 가계부와 공공데이터를 직접 찾아보고 답해요">
      <button v-if="messages.length" class="btn btn-sm btn-outline-secondary" :disabled="loading" @click="reset">
        <i class="bi bi-plus-lg me-1"></i>새 대화
      </button>
      <RouterLink to="/challenges/recommend" class="btn btn-sm btn-outline-secondary"><i class="bi bi-stars me-1"></i>AI 챌린지 추천</RouterLink>
    </PageHeader>

    <div class="card">
      <div ref="listEl" class="chat-list">
        <div v-if="!messages.length" class="intro text-center">
          <div class="stat-icon mx-auto mb-3"><i class="bi bi-stars"></i></div>
          <h6 class="fw-bold mb-1">무엇이든 물어보세요</h6>
          <p class="small text-secondary mb-3">
            내 가계부와 물가·가격 공공데이터를 찾아본 뒤 답해요.
          </p>
          <div class="chips justify-content-center">
            <button v-for="q in SUGGESTIONS" :key="q" class="chip" @click="send(q)">{{ q }}</button>
          </div>
        </div>

        <template v-for="(m, i) in messages" :key="i">
          <div v-if="m.role === 'user'" class="bubble-row mine">
            <div class="bubble user pre-wrap">{{ m.content }}</div>
          </div>
          <div v-else class="bubble-row">
            <div class="avatar"><i class="bi bi-stars"></i></div>
            <div class="bubble bot" :class="{ error: m.error }">
              <div class="pre-wrap">{{ m.content }}</div>
              <div v-if="sourceLabels(m.steps).length" class="sources">
                <span class="label">찾아본 데이터</span>
                <span v-for="s in sourceLabels(m.steps)" :key="s" class="badge badge-primary-soft">{{ s }}</span>
              </div>
              <div v-if="m.links?.length" class="chips mt-2">
                <RouterLink v-for="l in m.links" :key="l.to" :to="l.to" class="chip small">
                  {{ l.label }} <i class="bi bi-arrow-right-short"></i>
                </RouterLink>
              </div>
              <div v-if="IS_DEV && m.usage" class="usage">
                AI 호출 {{ m.usage.ai_calls }}회 · 토큰 {{ (m.usage.total_tokens + (m.usage.embed_tokens || 0)).toLocaleString() }}
              </div>
            </div>
          </div>
        </template>

        <div v-if="loading" class="bubble-row">
          <div class="avatar"><i class="bi bi-stars"></i></div>
          <div class="bubble bot text-secondary">
            <span class="spinner-border spinner-border-sm me-2"></span>데이터를 찾아보고 있어요…
          </div>
        </div>
      </div>

      <form class="composer" @submit.prevent="send()">
        <textarea
          v-model="input" class="form-control" rows="1" :maxlength="MAX_LENGTH" :disabled="loading"
          placeholder="예: 이번 달 외식비를 줄이려면 어떻게 해야 해?" @keydown="onKeydown"
        ></textarea>
        <button class="btn btn-moi" :disabled="loading || !input.trim()" aria-label="보내기">
          <i class="bi bi-send"></i>
        </button>
      </form>
    </div>
    <p class="small text-secondary mt-2 mb-0">
      <i class="bi bi-info-circle me-1"></i>AI 답은 틀릴 수 있어요. 금액은 링크된 화면에서 한 번 더 확인해 주세요. 하루 30번까지 물어볼 수 있어요.
    </p>
  </div>
</template>

<style scoped>
.coach { max-width: 760px; }
.chat-list { height: min(62vh, 640px); overflow-y: auto; padding: 1.25rem; display: flex; flex-direction: column; gap: 0.9rem; }
.intro { margin: auto 0; padding: 1rem 0; }
.intro .chip { font-size: 0.82rem; }
.bubble-row { display: flex; gap: 0.6rem; align-items: flex-start; }
.bubble-row.mine { justify-content: flex-end; }
.avatar {
  flex: none; width: 32px; height: 32px; border-radius: 10px; display: grid; place-items: center;
  background: var(--moi-primary-soft); color: var(--moi-primary);
}
.bubble { max-width: 82%; padding: 0.7rem 0.95rem; border-radius: 14px; font-size: 0.93rem; line-height: 1.6; }
.bubble.user { background: var(--moi-navy); color: #fff; border-bottom-right-radius: 4px; }
.bubble.bot { background: #f5f7fa; border: 1px solid var(--moi-border); border-top-left-radius: 4px; }
.bubble.bot.error { background: var(--moi-negative-soft); border-color: #f6c9ca; color: var(--moi-negative); }
.sources { display: flex; flex-wrap: wrap; align-items: center; gap: 0.3rem; margin-top: 0.6rem; }
.sources .label { font-size: 0.75rem; color: var(--moi-text-sub); margin-right: 0.15rem; }
.usage { margin-top: 0.5rem; font-size: 0.72rem; color: #98a2b3; }
.composer { display: flex; gap: 0.5rem; padding: 0.85rem; border-top: 1px solid var(--moi-border); }
.composer textarea { resize: none; }
</style>
