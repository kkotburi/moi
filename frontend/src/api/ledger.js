import client from './client'

export const fetchCategories = () => client.get('/categories/')
// params: { start, end, category, page, page_size }
export const fetchExpenses = (params) => client.get('/expenses/', { params })
export const createExpense = (data) => client.post('/expenses/', data)
export const updateExpense = (id, data) => client.patch(`/expenses/${id}/`, data)
export const deleteExpense = (id) => client.delete(`/expenses/${id}/`)
export const fetchSummary = (params) => client.get('/analysis/summary/', { params })
// 통계 비교 (가계동향·물가지수)
export const fetchBenchmark = (params) => client.get('/analysis/benchmark/', { params })
export const fetchInflation = (params) => client.get('/analysis/inflation/', { params })
