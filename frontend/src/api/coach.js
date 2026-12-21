import client from './client'

// 소비 패턴 분석 → 챌린지 추천 Agent. AI 가 실패해도 200 (status: ok | fallback | insufficient)
export const recommendChallenges = (start, end) => client.post('/coach/challenge-recommendations/', { start, end })
