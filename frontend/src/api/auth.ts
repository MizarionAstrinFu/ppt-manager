import api from './client'

export interface User {
  id: number
  username: string
  email: string
  created_at: string
}

export const authApi = {
  register(data: { username: string; email: string; password: string; code: string }) {
    return api.post<User>('/api/auth/register', data)
  },

  sendCode(email: string) {
    return api.post<{ message: string }>('/api/auth/send-code', { email })
  },

  resetPassword(data: { email: string; code: string; new_password: string }) {
    return api.post<{ message: string }>('/api/auth/reset-password', data)
  },

  login(data: { email: string; password: string }) {
    return api.post<{ access_token: string; token_type: string }>('/api/auth/login', data)
  },

  getMe() {
    return api.get<User>('/api/auth/me')
  },

  deleteAccount() {
    return api.delete('/api/auth/me')
  },
}
