import { createContext, useCallback, useContext, useEffect, useMemo, useReducer, useState, type ReactNode } from 'react'
import { api, tokenStore } from './api'
import { cartReducer, type CartAction, type CartLine } from './cart'
import type { User } from './types'

interface Session {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
  cart: CartLine[]
  dispatchCart: (action: CartAction) => void
}

const SessionContext = createContext<Session | null>(null)

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(Boolean(tokenStore.get()))
  const [cart, dispatchCart] = useReducer(cartReducer, [])

  useEffect(() => {
    if (!tokenStore.get()) return
    api
      .me()
      .then(setUser)
      .catch(() => tokenStore.set(null))
      .finally(() => setLoading(false))
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const { access_token } = await api.login(email, password)
    tokenStore.set(access_token)
    setUser(await api.me())
  }, [])

  const logout = useCallback(() => {
    tokenStore.set(null)
    setUser(null)
    dispatchCart({ type: 'clear' })
  }, [])

  const value = useMemo(() => ({ user, loading, login, logout, cart, dispatchCart }), [user, loading, login, logout, cart])
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}

export function useSession(): Session {
  const ctx = useContext(SessionContext)
  if (!ctx) throw new Error('useSession must be used inside SessionProvider')
  return ctx
}
