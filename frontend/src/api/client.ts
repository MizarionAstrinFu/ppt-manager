import axios from 'axios'
import { ElMessage } from 'element-plus'

const api = axios.create({
  // 同源部署：留空则用相对路径，开发时走 Vite 代理，生产时由后端直接处理
  baseURL: import.meta.env.VITE_API_URL || '',
  timeout: 300000, // 5 分钟，适配大文件上传（尤其通过限速的隧道访问时）
})

// 请求拦截：自动带上 JWT
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 响应拦截：统一错误处理
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    // 超时或网络断开（没有收到后端响应）
    if (!error.response) {
      if (error.code === 'ECONNABORTED') {
        ElMessage.error('请求超时，文件可能较大或网络较慢，请重试')
      } else {
        ElMessage.error('网络连接失败，请检查网络后重试')
      }
      return Promise.reject(error)
    }

    // 401 统一跳登录
    if (error.response.status === 401 && error.config?.url !== '/api/auth/login') {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
      window.location.href = '/login'
      return Promise.reject(error)
    }

    // 下载请求（responseType: blob）的错误响应体是 Blob，需要异步读取才能拿到 detail
    if (error.response.data instanceof Blob) {
      try {
        const text = await error.response.data.text()
        const detail = JSON.parse(text).detail
        ElMessage.error(detail || '请求失败')
      } catch {
        ElMessage.error('请求失败')
      }
      return Promise.reject(error)
    }

    const msg = error.response?.data?.detail || '请求失败'
    ElMessage.error(typeof msg === 'string' ? msg : '请检查填写的内容')
    return Promise.reject(error)
  },
)

export default api
