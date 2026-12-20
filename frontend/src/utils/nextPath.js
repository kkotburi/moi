// 로그인·가입·저장 뒤 돌아갈 주소 (?next=). 앱 안 주소만 받고, 아니면 빈 문자열
export function nextPath(value) {
  return typeof value === 'string' && /^\/(?![/\\])/.test(value) ? value : ''
}
