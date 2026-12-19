import client from './client'

export const signup = (data) => client.post('/accounts/signup/', data)
// 가입 전 중복 확인: { username } 또는 { nickname } → { username: { available, message } }
export const checkAvailability = (params) => client.get('/accounts/availability/', { params })
export const login = (data) => client.post('/accounts/login/', data)
export const logout = () => client.post('/accounts/logout/')
export const fetchMe = () => client.get('/accounts/user/')
export const updateMe = (data) => client.patch('/accounts/user/', data)
export const changePassword = (data) => client.post('/accounts/password/change/', data)
export const withdraw = (password) => client.delete('/accounts/withdraw/', { data: { password } })

export const fetchProfile = (username) => client.get(`/profiles/${username}/`)
export const follow = (username) => client.post(`/profiles/${username}/follow/`)
export const unfollow = (username) => client.delete(`/profiles/${username}/follow/`)
export const fetchFollowers = (username) => client.get(`/profiles/${username}/followers/`)
export const fetchFollowings = (username) => client.get(`/profiles/${username}/followings/`)
