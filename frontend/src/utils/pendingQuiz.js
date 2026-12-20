// 로그인 전에 본 간이 검사 답을 잠시 맡아 두었다가 가입(또는 로그인)한 뒤 저장 (12/19 회의 유저 2)
// 브라우저 탭을 닫으면 사라지도록 sessionStorage 에 둠
import { submitQuiz } from '@/api/surveys'

const KEY = 'moi-pending-quiz'

export function keepPendingQuiz(answers) {
  sessionStorage.setItem(KEY, JSON.stringify(answers))
}

export function hasPendingQuiz() {
  return !!sessionStorage.getItem(KEY)
}

function takePendingQuiz() {
  const raw = sessionStorage.getItem(KEY)
  sessionStorage.removeItem(KEY)
  try {
    const answers = JSON.parse(raw)
    return answers && typeof answers === 'object' ? answers : null
  } catch {
    return null
  }
}

// 맡아 둔 답이 있으면 내 결과로 저장. 저장했으면 true (문항이 바뀌어 실패하면 false → 다시 검사)
export async function savePendingQuiz(auth) {
  const answers = takePendingQuiz()
  if (!answers) return false
  try {
    await submitQuiz(answers)
    await auth.loadMe()
    return true
  } catch {
    return false
  }
}
