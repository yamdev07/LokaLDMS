import axios, { AxiosError, type InternalAxiosRequestConfig } from 'axios'

const ACCESS_KEY = 'ldms_access'
const REFRESH_KEY = 'ldms_refresh'

export const tokenStore = {
  get access() {
    return localStorage.getItem(ACCESS_KEY)
  },
  get refresh() {
    return localStorage.getItem(REFRESH_KEY)
  },
  set(access: string, refresh?: string) {
    localStorage.setItem(ACCESS_KEY, access)
    if (refresh) localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear() {
    localStorage.removeItem(ACCESS_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

const api = axios.create({ baseURL: '/api' })

api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = tokenStore.access
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

let refreshing: Promise<string | null> | null = null

async function tryRefresh(): Promise<string | null> {
  const refresh = tokenStore.refresh
  if (!refresh) return null
  try {
    const { data } = await axios.post('/api/auth/token/refresh/', { refresh })
    tokenStore.set(data.access, data.refresh)
    return data.access
  } catch {
    return null
  }
}

api.interceptors.response.use(
  (res) => res,
  async (error: AxiosError) => {
    const original = error.config as InternalAxiosRequestConfig & { _retried?: boolean }
    if (error.response?.status === 401 && original && !original._retried && tokenStore.refresh) {
      original._retried = true
      refreshing = refreshing ?? tryRefresh()
      const newAccess = await refreshing
      refreshing = null
      if (newAccess) {
        original.headers.Authorization = `Bearer ${newAccess}`
        return api(original)
      }
      tokenStore.clear()
      if (location.pathname !== '/login') location.assign('/login')
    }
    return Promise.reject(error)
  },
)

/** Extrait un message d'erreur lisible depuis une réponse DRF. */
export function errorMessage(error: unknown): string {
  const err = error as AxiosError<any>
  const data = err.response?.data
  if (!data) return err.message || 'Erreur réseau.'
  if (typeof data === 'string') return data
  if (data.detail) return data.detail
  const parts: string[] = []
  for (const [key, val] of Object.entries(data)) {
    const text = Array.isArray(val) ? val.join(' ') : JSON.stringify(val)
    parts.push(key === 'non_field_errors' ? text : `${key}: ${text}`)
  }
  return parts.join(' · ') || 'Une erreur est survenue.'
}

export default api
