import client from './client'

export const fetchKinds = () => client.get('/kinds/')
export const fetchProducts = (params) => client.get('/products/', { params })
export const fetchProduct = (id) => client.get(`/products/${id}/`)
// params: { sido: '경상북도,대구광역시', sigungu, business_type, restaurant, max_price, q, page }
export const fetchShops = (params) => client.get('/shops/', { params })
export const fetchShopFilters = (sido) => client.get('/shops/filters/', { params: sido ? { sido } : {} })

// 주변 절약 판매처. params: { sido, sigungu } 또는 { lat, lng, radius_km, mode } 에 my_price(선택)와, 생필품은 product, 외식·서비스는 business_type 과 q
export const fetchProductOffers = (params) => client.get('/nearby/product-offers/', { params })
export const fetchShopOffers = (params) => client.get('/nearby/good-price-shops/', { params })
export const fetchMenuOptions = (params) => client.get('/nearby/menu-options/', { params })

// 시뮬레이션의 실제 절약 방법. params: { category: 코드, my_price: 목표 금액, sido, sigungu(선택, 함께) }
export const fetchSavingTips = (params) => client.get('/saving-tips/', { params })
