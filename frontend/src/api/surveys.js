import client from './client'

export const fetchQuestions = () => client.get('/surveys/questions/')
export const fetchTypes = () => client.get('/surveys/types/')
export const submitQuiz = (answers) => client.post('/surveys/results/', { answers })
// 로그인 없이 결과만 계산 (저장 안 함)
export const previewQuiz = (answers) => client.post('/surveys/preview/', { answers })
export const fetchResults = (params) => client.get('/surveys/results/', { params })
export const analyzeLedger = (start, end) => client.post('/surveys/ledger-analysis/', { start, end })
