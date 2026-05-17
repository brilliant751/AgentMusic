import { create } from 'zustand'

type AuthStatus = 'idle' | 'loading' | 'authenticated' | 'error'

interface AuthState {
  userId: string | null
  token: string | null
  status: AuthStatus
  error: string | null
  login: (userId: string, token: string) => void
  logout: () => void
  setError: (message: string | null) => void
}

export const useAuthStore = create<AuthState>()((set, get) => ({
  userId: null,
  token: null,
  status: 'idle',
  error: null,
  login: (userId, token) => {
    set({ userId, token, status: 'authenticated', error: null })
  },
  logout: () => {
    set({ userId: null, token: null, status: 'idle', error: null })
  },
  setError: (message) => {
    if (message) {
      set({ status: 'error', error: message })
      return
    }

    const { token, userId } = get()
    const nextStatus = token && userId ? 'authenticated' : 'idle'
    set({ status: nextStatus, error: null })
  },
}))
