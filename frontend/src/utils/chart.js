// 선그래프 눈금: 값들을 감싸는 딱 떨어지는 눈금 3~6개 (가격 변화가 보이게 0부터 시작하지 않음)
export function niceTicks(values) {
  if (!values.length) return []
  const min = Math.min(...values)
  const max = Math.max(...values)
  // 값이 모두 같거나 변화가 아주 작으면 가격의 4%를 폭으로 잡아, 몇 원 차이가 크게 부풀려 보이지 않게 함
  const span = Math.max(max - min, max * 0.04, 4)
  const raw = span / 4
  const unit = 10 ** Math.floor(Math.log10(raw))
  const step = Math.max(1, [1, 2, 5, 10].map((n) => n * unit).find((n) => n >= raw))
  const low = Math.max(0, Math.floor(min / step) * step)
  let high = Math.ceil(max / step) * step
  while (high - low < step * 2) high += step
  const ticks = []
  for (let t = low; t <= high + step / 2; t += step) ticks.push(Math.round(t))
  return ticks
}

// 날짜 글자가 겹치지 않게 고름: 마지막은 늘 보이고, 앞으로 가며 gap(px) 이상 떨어진 것만
export function pickLabels(dots, gap) {
  const picked = []
  for (const dot of [...dots].reverse()) {
    if (!picked.length || picked[0].x - dot.x >= gap) picked.unshift(dot)
  }
  return picked
}
