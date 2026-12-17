import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  apiRequest,
  clearSession,
  getStoredRefreshToken,
  setSession,
  setSessionEndHandler,
  type TokenPair,
} from '../../lib/api'
import {
  AuthContext,
  type AuthContextValue,
  type AuthStatus,
  type RegisterInput,
  type User,
} from './authContext'

function fetchCurrentUser(): Promise<User> {
  return apiRequest<User>('/users/me', { auth: true })
}

function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [status, setStatus] = useState<AuthStatus>(() =>
    getStoredRefreshToken() ? 'loading' : 'anonymous',
  )

  const signOutLocally = useCallback(() => {
    setUser(null)
    setStatus('anonymous')
  }, [])

  useEffect(() => {
    setSessionEndHandler(signOutLocally)
    return () => setSessionEndHandler(null)
  }, [signOutLocally])

  // Restore the session from a stored refresh token. Under StrictMode this runs twice,
  // but both runs share one refresh request (see refreshSession in lib/api.ts).
  useEffect(() => {
    if (!getStoredRefreshToken()) return
    let cancelled = false
    fetchCurrentUser()
      .then((me) => {
        if (cancelled) return
        setUser(me)
        setStatus('authenticated')
      })
      .catch(() => {
        if (!cancelled) signOutLocally()
      })
    return () => {
      cancelled = true
    }
  }, [signOutLocally])

  const login = useCallback(async (username: string, password: string) => {
    const pair = await apiRequest<TokenPair>('/auth/login', {
      method: 'POST',
      body: { username: username.trim(), password },
    })
    setSession(pair)
    try {
      setUser(await fetchCurrentUser())
      setStatus('authenticated')
    } catch (error) {
      clearSession()
      throw error
    }
  }, [])

  const register = useCallback(
    async ({ username, email, password }: RegisterInput) => {
      await apiRequest<User>('/auth/register', {
        method: 'POST',
        body: { username: username.trim(), email: email.trim(), password },
      })
      await login(username, password)
    },
    [login],
  )

  const logout = useCallback(async () => {
    const refreshToken = getStoredRefreshToken()
    clearSession()
    signOutLocally()
    if (!refreshToken) return
    try {
      await apiRequest<void>('/auth/logout', {
        method: 'POST',
        body: { refresh_token: refreshToken },
      })
    } catch {
      // Already logged out locally; the token expires on its own within 24 hours.
    }
  }, [signOutLocally])

  const value = useMemo<AuthContextValue>(
    () => ({ status, user, login, register, logout }),
    [status, user, login, register, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export default AuthProvider
