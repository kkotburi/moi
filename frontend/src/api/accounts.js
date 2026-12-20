import client from './client'

export const signup = (data) => client.post('/accounts/signup/', data)
// 가입 전 중복 확인: { username } 또는 { nickname } → { username: { available, message } }
export const checkAvailability = (params) => client.get('/accounts/availability/', { params })
export const login = (data) => client.post('/accounts/login/', data)
export const logout = () => client.post('/accounts/logout/')
export const fetchMe = () => client.get('/accounts/user/')
export const updateMe = (data) => client.patch('/accounts/user/', data)
export const changePassword = (data) => client.post('/accounts/password/change/', data)
// 탈퇴 전 비밀번호 확인: 맞으면 204, 틀리면 400
export const checkPassword = (password) => client.post('/accounts/password/check/', { password })
export const withdraw = (password) => client.delete('/accounts/withdraw/', { data: { password } })
// 프로필 사진: 서버가 256px JPEG로 다시 저장해서 { avatar: 주소 } 를 돌려줌
export function uploadAvatar(file) {
  const body = new FormData()
  body.append('avatar', file)
  return client.put('/accounts/avatar/', body)
}
export const deleteAvatar = () => client.delete('/accounts/avatar/')

export const fetchProfile = (username) => client.get(`/profiles/${username}/`)
export const follow = (username) => client.post(`/profiles/${username}/follow/`)
export const unfollow = (username) => client.delete(`/profiles/${username}/follow/`)
export const fetchFollowers = (username) => client.get(`/profiles/${username}/followers/`)
export const fetchFollowings = (username) => client.get(`/profiles/${username}/followings/`)
