import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { apiRequest } from '../utils/api'

const AuthContext = createContext(null)

const TOKEN_STORAGE_KEY = 'ticketverse_jwt'

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_STORAGE_KEY))
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(localStorage.getItem(TOKEN_STORAGE_KEY)))

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
    setToken(null)
    setUser(null)
  }, [])

  useEffect(() => {
    let active = true
    if (!token) {
      setLoading(false)
      return undefined
    }
    apiRequest('/api/auth/me', { token })
      .then((me) => {
        if (active) setUser(me)
      })
      .catch(() => {
        if (active) logout()
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token, logout])

  const loginSuccess = useCallback((tokenResponse) => {
    localStorage.setItem(TOKEN_STORAGE_KEY, tokenResponse.access_token)
    setToken(tokenResponse.access_token)
    setUser(tokenResponse.user)
  }, [])

  return (
    <AuthContext.Provider value={{ token, user, loading, loginSuccess, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
