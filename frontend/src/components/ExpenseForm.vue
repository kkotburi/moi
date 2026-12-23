<script setup>
// 가계부 기록 추가·수정 칸. expense 를 주면 그 기록을 고치고, 없으면 새로 추가함
import { onMounted, reactive, ref } from 'vue'
import { createExpense, updateExpense } from '@/api/ledger'
import FormAlert from '@/components/FormAlert.vue'
import { errorMessage } from '@/utils/error'
import { count, today } from '@/utils/format'
import { formProblem } from '@/utils/formCheck'
import { MAX_AMOUNT } from '@/utils/limits'

const props = defineProps({ categories: { type: Array, required: true }, expense: { type: Object, default: null } })
const emit = defineEmits(['saved', 'cancel'])

const emptyForm = () => ({ spent_on: today(), category: '', title: '', amount: '', is_planned: true, memo: '' })
const pick = ({ spent_on, category, title, amount, is_planned, memo }) => ({ spent_on, category, title, amount: Number(amount), is_planned, memo })
const form = reactive(props.expense ? pick(props.expense) : emptyForm())
const error = ref('')
const submitting = ref(false)
const dateEl = ref(null)
const amountEl = ref(null)
const isUpcoming = (date) => date > today()

const withComma = (amount) => (amount === '' ? '' : count(amount))

// 금액을 쓰는 동안 쉼표를 넣어 줌. 중간을 고쳐도 커서가 끝으로 튀지 않게 커서 앞 숫자 개수를 기준으로 되돌림
function onAmount(event) {
  const el = event.target
  const digitsOf = (text) => text.split('.')[0].replace(/\D/g, '') // 소수점 아래는 버림
  const digits = digitsOf(el.value).slice(0, 12)
  let left = digitsOf(el.value.slice(0, el.selectionStart)).replace(/^0+(?=\d)/, '').length
  form.amount = digits ? Number(digits) : ''
  el.value = withComma(form.amount)
  let caret = 0
  while (left > 0 && caret < el.value.length) {
    if (el.value[caret] !== ',') left -= 1
    caret += 1
  }
  if (event.inputType === 'deleteContentForward' && el.value[caret] === ',') caret += 1 // Delete 키가 쉼표에서 멈추지 않게
  el.setSelectionRange(caret, caret)
}

// 쉼표가 들어가 글자 칸이라 min·max 를 쓸 수 없어 직접 확인
function amountProblem() {
  if (form.amount === '') return '' // 빈칸은 required 가 알림
  if (form.amount < 1) return '금액은 1 이상으로 입력해 주세요.'
  return form.amount > MAX_AMOUNT ? `금액은 ${count(MAX_AMOUNT)} 이하로 입력해 주세요.` : ''
}

async function submit(event) {
  if (submitting.value) return
  amountEl.value.setCustomValidity(amountProblem())
  error.value = formProblem(event.target)
  if (error.value) return
  const body = { ...form }
  submitting.value = true
  try {
    if (props.expense) await updateExpense(props.expense.id, body)
    else await createExpense(body)
    if (!props.expense) Object.assign(form, emptyForm(), { category: body.category })
    emit('saved', body)
  } catch (e) {
    error.value = errorMessage(e) // 입력한 내용은 그대로 둠
  } finally {
    submitting.value = false
  }
}

// 목록에서 '수정'을 누르면 그 자리에서 이어서 고치도록 커서만 옮기고 화면은 움직이지 않음
onMounted(() => { if (props.expense) dateEl.value.focus({ preventScroll: true }) })
</script>

<template>
  <form novalidate @submit.prevent="submit">
    <div class="row g-2 mb-2">
      <div :class="expense ? 'col-sm-6' : 'col-12'">
        <input ref="dateEl" v-model="form.spent_on" type="date" class="form-control" required aria-label="날짜" data-label="날짜" data-test="spent-on" />
      </div>
      <p v-if="!expense && form.spent_on && isUpcoming(form.spent_on)" class="col-12 small text-secondary mb-0" data-test="upcoming-hint">
        아직 오지 않은 날짜예요. 예정 지출로 저장하고, 그날이 되면 합계에 넣어요.
      </p>
      <div :class="expense ? 'col-sm-6' : 'col-12'">
        <select v-model="form.category" class="form-select" required aria-label="카테고리" data-label="카테고리">
          <option value="" disabled>카테고리</option>
          <option v-for="c in categories" :key="c.id" :value="c.id">{{ c.name }}</option>
        </select>
      </div>
      <div :class="expense ? 'col-sm-6' : 'col-12'">
        <input v-model="form.title" class="form-control" maxlength="50" placeholder="내용 (예: 점심)" required aria-label="내용" data-label="내용" />
      </div>
      <div :class="expense ? 'col-sm-6' : 'col-12'">
        <input ref="amountEl" :value="withComma(form.amount)" type="text" inputmode="numeric" autocomplete="off" class="form-control"
               placeholder="금액 (원)" required aria-label="금액 (원)" data-label="금액" data-test="amount" @input="onAmount" />
      </div>
    </div>
    <div class="btn-group w-100 mb-2" role="group" aria-label="소비 종류">
      <button type="button" class="btn btn-sm" :class="form.is_planned ? 'btn-moi' : 'btn-outline-secondary'"
              :aria-pressed="form.is_planned" data-test="planned" @click="form.is_planned = true">계획한 소비</button>
      <button type="button" class="btn btn-sm" :class="!form.is_planned ? 'btn-warning' : 'btn-outline-secondary'"
              :aria-pressed="!form.is_planned" data-test="impulse" @click="form.is_planned = false">충동 소비</button>
    </div>
    <input v-model="form.memo" class="form-control mb-3" maxlength="200" placeholder="메모 (선택)" aria-label="메모 (선택)" />
    <FormAlert :message="error" />
    <div class="d-flex gap-2">
      <button type="submit" class="btn btn-moi flex-grow-1" :disabled="submitting">{{ expense ? '저장' : '추가' }}</button>
      <button v-if="expense" type="button" class="btn btn-outline-secondary" :disabled="submitting" @click="emit('cancel')">취소</button>
    </div>
  </form>
</template>
