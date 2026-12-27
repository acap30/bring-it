import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { matchPath, useLocation, useNavigate } from 'react-router'
import {
  apiRequest,
  clearSession,
  getStoredRefreshToken,
  setSession,
  setSessionEndHandler,
  type TokenPair,
} from '../../lib/api'
import { joinRoomAsGuest, leaveRoom } from '../rooms/roomsApi'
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

async function revokeRefreshToken(refreshToken: string): Promise<void> {
  try {
    await apiRequest<void>('/auth/logout', {
      method: 'POST',
      body: { refresh_token: refreshToken },
    })
  } catch {
    // The session is already gone locally; the token expires on its own within 24 hours.
  }
}

function AuthProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const [user, setUser] = useState<User | null>(null)
  const [status, setStatus] = useState<AuthStatus>(() =>
    getStoredRefreshToken() ? 'loading' : 'anonymous',
  )

  const signOutLocally = useCallback(() => {
    setUser(null)
    setStatus('anonymous')
  }, [])

  useEffect(() => {
    setSessionEndHandler((guestRoomCode) => {
      signOutLocally()
      // A guest can't do anything more on their room's page. Other pages work without a session.
      const openRoom = matchPath('/room/:roomCode', pathname)?.params.roomCode
      if (guestRoomCode && openRoom?.toUpperCase() === guestRoomCode) {
        navigate('/', { replace: true, state: { guestSessionOver: true } })
      }
    })
    return () => setSessionEndHandler(null)
  }, [signOutLocally, navigate, pathname])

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

  const startSession = useCallback(
    async (pair: TokenPair, guestRoomCode?: string) => {
      const replacedToken = getStoredRefreshToken()
      setSession(pair, guestRoomCode)
      if (replacedToken) void revokeRefreshToken(replacedToken)
      try {
        setUser(await fetchCurrentUser())
        setStatus('authenticated')
      } catch (error) {
        clearSession()
        signOutLocally()
        throw error
      }
    },
    [signOutLocally],
  )

  // Nobody can come back as this guest once the session is replaced, so free their place in
  // the room first. Best effort: a failure must not stop the user from switching.
  const leaveGuestRoom = useCallback(async () => {
    if (!user?.guest_room_code) return
    try {
      await leaveRoom(user.guest_room_code)
    } catch {
      // Already left, or the room has ended.
    }
  }, [user])

  const login = useCallback(
    async (username: string, password: string) => {
      const pair = await apiRequest<TokenPair>('/auth/login', {
        method: 'POST',
        body: { username: username.trim(), password },
      })
      await leaveGuestRoom()
      await startSession(pair)
    },
    [leaveGuestRoom, startSession],
  )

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

  const joinAsGuest = useCallback(
    async (roomCode: string, displayName: string) => {
      // Join first: if it fails, the current session stays as it is.
      const pair = await joinRoomAsGuest(roomCode, displayName)
      await leaveGuestRoom()
      await startSession(pair, roomCode)
    },
    [leaveGuestRoom, startSession],
  )

  const logout = useCallback(async () => {
    // Accounts skip the await: they must be signed out before the caller navigates.
    if (user?.is_guest) await leaveGuestRoom()
    const refreshToken = getStoredRefreshToken()
    clearSession()
    signOutLocally()
    if (refreshToken) await revokeRefreshToken(refreshToken)
  }, [user, leaveGuestRoom, signOutLocally])

  const checkSession = useCallback(async () => {
    try {
      await fetchCurrentUser()
    } catch {
      // A rejected session is handled by the session-end handler; ignore network errors.
    }
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({ status, user, login, register, joinAsGuest, logout, checkSession }),
    [status, user, login, register, joinAsGuest, logout, checkSession],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export default AuthProvider
