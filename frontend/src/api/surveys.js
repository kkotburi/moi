import client from './client'

export const fetchQuestions = () => client.get('/surveys/questions/')
export const fetchTypes = () => client.get('/surveys/types/')
export const submitQuiz = (answers) => client.post('/surveys/results/', { answers })
export const fetchResults = (params) => client.get('/surveys/results/', { params })
export const analyzeLedger = (start, end) => client.post('/surveys/ledger-analysis/', { start, end })
