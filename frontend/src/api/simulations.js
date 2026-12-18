import client from './client'

// data: { start, end, items: [{ category, target_amount }], title? }
export const previewSimulation = (data) => client.post('/simulations/preview/', data)
export const saveSimulation = (data) => client.post('/simulations/', data)
// params: { page }
export const fetchSimulations = (params) => client.get('/simulations/', { params })
export const deleteSimulation = (id) => client.delete(`/simulations/${id}/`)
