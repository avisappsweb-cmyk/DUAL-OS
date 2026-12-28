import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api, clearNativeSession, isNative, jsonBody, setNativeSession } from './api'
import type { Business, User } from './types'

interface AuthResponse {
  user: User
  business: Business
  businesses: { business_id: string; name: string; slug: string; role: string }[]
  access_token?: string
  csrf_token?: string
}

interface AuthContextValue {
  user: User | null
  business: Business | null
  businesses: AuthResponse['businesses']
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (name: string, email: string, password: string, businessName: string) => Promise<void>
  logout: () => Promise<void>
  selectBusiness: (businessId: string) => Promise<void>
  refresh: () => Promise<void>
  setBusiness: (business: Business) => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

function applySession(data: AuthResponse) {
  localStorage.setItem('aibios_business', data.business.id)
  if (isNative && data.access_token && data.csrf_token) setNativeSession(data.access_token, data.csrf_token)
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [business, setBusinessState] = useState<Business | null>(null)
  const [businesses, setBusinesses] = useState<AuthResponse['businesses']>([])
  const [loading, setLoading] = useState(true)

  const refresh = async () => {
    try {
      const data = await api<AuthResponse>('/auth/me')
      setUser(data.user)
      setBusinessState(data.business)
      setBusinesses(data.businesses)
      applySession(data)
    } catch {
      setUser(null)
      setBusinessState(null)
      setBusinesses([])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void refresh()
  }, [])

  const login = async (email: string, password: string) => {
    const data = await api<AuthResponse>('/auth/login', { method: 'POST', body: jsonBody({ email, password }) })
    applySession(data)
    setUser(data.user)
    setBusinessState(data.business)
    setBusinesses(data.businesses)
  }

  const register = async (name: string, email: string, password: string, businessName: string) => {
    const data = await api<AuthResponse>('/auth/register', { method: 'POST', body: jsonBody({ name, email, password, business_name: businessName }) })
    applySession(data)
    setUser(data.user)
    setBusinessState(data.business)
    setBusinesses(data.businesses)
  }

  const logout = async () => {
    await api('/auth/logout', { method: 'POST' })
    localStorage.removeItem('aibios_business')
    clearNativeSession()
    setUser(null)
    setBusinessState(null)
    setBusinesses([])
  }

  const selectBusiness = async (businessId: string) => {
    const data = await api<AuthResponse>('/auth/select-business', { method: 'POST', body: jsonBody({ business_id: businessId }) })
    applySession(data)
    setBusinessState(data.business)
  }

  const setBusiness = (next: Business) => setBusinessState(next)

  return (
    <AuthContext.Provider value={{ user, business, businesses, loading, login, register, logout, selectBusiness, refresh, setBusiness }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
