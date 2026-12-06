import axios from 'axios'

const KEY_STORAGE = 'deepcrop.apiKey'
export const AUTH_EVENT = 'deepcrop:unauthorized'

export const getApiKey = () => localStorage.getItem(KEY_STORAGE) ?? ''
export const setApiKey = (key: string) => localStorage.setItem(KEY_STORAGE, key.trim())

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
  timeout: 45_000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Hosted backends require X-API-Key; a local backend has auth off and ignores it.
apiClient.interceptors.request.use((cfg) => {
  const key = getApiKey()
  if (key) cfg.headers.set('X-API-Key', key)
  return cfg
})

apiClient.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) window.dispatchEvent(new Event(AUTH_EVENT))
    console.error('[API Error]:', err.response?.data || err.message)
    return Promise.reject(err)
  }
)
