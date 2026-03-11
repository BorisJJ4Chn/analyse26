import axios from 'axios'

const RETRY_DELAY = 1000

const axiosInstance = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
  timeout: 10000,
})

// 请求拦截器，自动添加认证token
axiosInstance.interceptors.request.use(
  config => {
    const token = localStorage.getItem('token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  error => {
    return Promise.reject(error)
  }
)

const createRetryWrapper = (method) => {
  return async (...args) => {
    let lastError

    while (true) {
      try {
        return await axiosInstance[method](...args)
      } catch (error) {
        lastError = error

        if (error.response?.status < 500) {
          break
        }

        await new Promise(resolve => setTimeout(resolve, RETRY_DELAY))
      }
    }

    throw lastError
  }
}

export const request = {
  get: createRetryWrapper('get'),
  post: createRetryWrapper('post'),
  put: createRetryWrapper('put'),
  delete: createRetryWrapper('delete'),
  patch: createRetryWrapper('patch'),
  head: createRetryWrapper('head'),
  options: createRetryWrapper('options'),
}
