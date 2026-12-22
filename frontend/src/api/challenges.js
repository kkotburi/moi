import client from './client'

export const fetchChallenges = (params) => client.get('/challenges/', { params })
export const fetchChallenge = (id) => client.get(`/challenges/${id}/`)
export const createChallenge = (data) => client.post('/challenges/', data)
export const updateChallenge = (id, data) => client.patch(`/challenges/${id}/`, data)
export const deleteChallenge = (id) => client.delete(`/challenges/${id}/`)
export const fetchMembers = (id) => client.get(`/challenges/${id}/members/`)
export const joinChallenge = (id) => client.post(`/challenges/${id}/members/`)
export const leaveChallenge = (id) => client.delete(`/challenges/${id}/members/`)
export const likeChallenge = (id) => client.post(`/challenges/${id}/likes/`)
export const unlikeChallenge = (id) => client.delete(`/challenges/${id}/likes/`)
// 챌린지 규칙 시뮬레이션: { category | categories, start, end, rule_type?, rule_value?, quick?: { daily_count, unit_price },
//   substitute_options?: { mode: 'default'|'custom'|'none', unit_cost? } }
export const previewRule = (data) => client.post('/challenges/rule-preview/', data)
// 절약 방법 비교: previewRule 의 본문에서 rule_type·rule_value 를 뺀 것 → { days, candidates: [result 와 같은 모양] }
export const compareRules = (data) => client.post('/challenges/rule-compare/', data)
// 일일 기록 (성공 캘린더): 본인 기록만
export const fetchChallengeLogs = (id, params) => client.get(`/challenges/${id}/logs/`, { params })
export const saveChallengeLog = (id, date, value) => client.put(`/challenges/${id}/logs/${date}/`, { value })
export const deleteChallengeLog = (id, date) => client.delete(`/challenges/${id}/logs/${date}/`)
// 그날 가계부로 계산한 기록 제안값 (저장하지 않음)
export const fetchLedgerSuggestion = (id, date) => client.get(`/challenges/${id}/logs/${date}/ledger/`)
export const fetchRecommendations = (limit = 3) => client.get('/recommendations/challenges/', { params: { limit } })

// 모임 게시글
// 한 사람이 쓴 모임 글 (프로필): 공개 글만, 내 프로필이면 비공개 메모도
export const fetchAuthoredPosts = (username, page = 1) => client.get('/challenge-posts/', { params: { author: username, page } })
export const fetchChallengePosts = (id, params) => client.get(`/challenges/${id}/posts/`, { params })
export const fetchChallengePost = (id, postId) => client.get(`/challenges/${id}/posts/${postId}/`)
// 사진(images: File 목록)·지울 사진(remove_images: id 목록)이 있으면 multipart 로 보냄 (12/22)
function postBody({ images = [], remove_images: removeImages = [], ...fields }) {
  if (!images.length && !removeImages.length) return fields
  const body = new FormData()
  Object.entries(fields).forEach(([key, value]) => body.append(key, value))
  images.forEach((file) => body.append('images', file))
  removeImages.forEach((imageId) => body.append('remove_images', imageId))
  return body
}
export const createChallengePost = (id, data) => client.post(`/challenges/${id}/posts/`, postBody(data))
export const updateChallengePost = (id, postId, data) => client.patch(`/challenges/${id}/posts/${postId}/`, postBody(data))
export const deleteChallengePost = (id, postId) => client.delete(`/challenges/${id}/posts/${postId}/`)
export const likeChallengePost = (id, postId) => client.post(`/challenges/${id}/posts/${postId}/likes/`)
export const unlikeChallengePost = (id, postId) => client.delete(`/challenges/${id}/posts/${postId}/likes/`)
export const createChallengeComment = (id, postId, content) =>
  client.post(`/challenges/${id}/posts/${postId}/comments/`, { content })
export const deleteChallengeComment = (id, postId, commentId) =>
  client.delete(`/challenges/${id}/posts/${postId}/comments/${commentId}/`)
