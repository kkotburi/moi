import client from './client'

export const fetchPosts = (params) => client.get('/posts/', { params })
export const fetchPost = (id) => client.get(`/posts/${id}/`)
export const createPost = (data) => client.post('/posts/', data)
export const updatePost = (id, data) => client.patch(`/posts/${id}/`, data)
export const deletePost = (id) => client.delete(`/posts/${id}/`)
export const likePost = (id) => client.post(`/posts/${id}/likes/`)
export const unlikePost = (id) => client.delete(`/posts/${id}/likes/`)
export const createComment = (postId, content) => client.post(`/posts/${postId}/comments/`, { content })
export const deleteComment = (postId, commentId) => client.delete(`/posts/${postId}/comments/${commentId}/`)
