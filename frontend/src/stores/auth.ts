import { defineStore } from 'pinia'
import api, { tokenStore } from '@/api/client'
import type { RoleCode, User } from '@/types'

interface AuthState {
  user: User | null
  ready: boolean
}

export const useAuth = defineStore('auth', {
  state: (): AuthState => ({ user: null, ready: false }),

  getters: {
    isAuthenticated: (s) => !!s.user,
    roles: (s): RoleCode[] => s.user?.role_codes ?? [],
    isStaff: (s) =>
      !!s.user && s.user.role_codes.some((r) => r !== 'client'),
    isClient: (s) =>
      !!s.user && s.user.role_codes.length > 0 && s.user.role_codes.every((r) => r === 'client'),
  },

  actions: {
    hasRole(...codes: RoleCode[]): boolean {
      return this.roles.some((r) => codes.includes(r))
    },

    async login(username: string, password: string) {
      const { data } = await api.post('/auth/token/', { username, password })
      tokenStore.set(data.access, data.refresh)
      this.user = data.user
      this.ready = true
    },

    async fetchMe() {
      if (!tokenStore.access) {
        this.ready = true
        return
      }
      try {
        const { data } = await api.get('/users/me/')
        this.user = data
      } catch {
        this.user = null
        tokenStore.clear()
      } finally {
        this.ready = true
      }
    },

    logout() {
      this.user = null
      tokenStore.clear()
    },
  },
})
