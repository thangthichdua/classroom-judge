import { createContext, useContext, useEffect, useState } from 'react'
import { api, onSessionExpired } from './api.js'

const AuthCtx = createContext(null)
export const useAuth = () => useContext(AuthCtx)

export function AuthProvider({ children }) {
  // undefined: đang khôi phục phiên từ cookie refresh; null: chưa đăng nhập
  const [user, setUser] = useState(undefined)
  const [expired, setExpired] = useState(false)

  useEffect(() => {
    onSessionExpired(() => {
      setUser(null)
      setExpired(true)
    })
    // Tải lại trang làm mất access token trong bộ nhớ: dùng cookie refresh để lấy lại (single-flight trong api.js)
    api
      .refresh()
      .then((ok) => (ok ? api.get('/auth/me') : null))
      .then(setUser, () => setUser(null))
  }, [])

  const value = {
    user,
    expired,
    async login(email, password) {
      const { access_token } = await api.post('/auth/login', { email, password })
      api.setToken(access_token)
      setExpired(false)
      setUser(await api.get('/auth/me'))
    },
    async logout() {
      await api.post('/auth/logout').catch(() => {})
      api.setToken(null)
      setUser(null)
    },
  }
  return <AuthCtx.Provider value={value}>{children}</AuthCtx.Provider>
}
