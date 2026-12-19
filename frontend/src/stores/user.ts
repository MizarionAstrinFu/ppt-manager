import { defineStore } from 'pinia'
import { ref } from 'vue'
import { authApi, type User } from '../api/auth'

export const useUserStore = defineStore('user', () => {
  const user = ref<User | null>(null)
  const token = ref<string | null>(localStorage.getItem('token'))

  function setLogin(userData: User, tokenStr: string) {
    user.value = userData
    token.value = tokenStr
    localStorage.setItem('token', tokenStr)
    localStorage.setItem('user', JSON.stringify(userData))
  }

  function logout() {
    user.value = null
    token.value = null
    localStorage.removeItem('token')
    localStorage.removeItem('user')
  }

  async function fetchMe() {
    try {
      const res = await authApi.getMe()
      user.value = res.data
    } catch {
      logout()
    }
  }

  // 初始化时从 localStorage 恢复
  function init() {
    const saved = localStorage.getItem('user')
    if (saved && token.value) {
      user.value = JSON.parse(saved)
    }
  }

  return { user, token, setLogin, logout, fetchMe, init }
})
