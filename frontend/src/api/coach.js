import client from './client'

// history: [{ role: 'user' | 'assistant', content }]
export const askCoach = (message, history) => client.post('/coach/', { message, history })
