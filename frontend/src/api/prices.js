import client from './client'

export const fetchKinds = () => client.get('/kinds/')
export const fetchProducts = (params) => client.get('/products/', { params })
export const fetchProduct = (id) => client.get(`/products/${id}/`)
// params: { sido: '경상북도,대구광역시', sigungu, business_type, restaurant, max_price, q, page }
export const fetchShops = (params) => client.get('/shops/', { params })
export const fetchShopFilters = (sido) => client.get('/shops/filters/', { params: sido ? { sido } : {} })
