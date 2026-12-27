import { createContext, useContext } from 'react'

export type User = {
  id: number
  username: string
  /** Null for guests. */
  email: string | null
  created_at: string
  is_guest: boolean
  /** The only room a guest can use; null for accounts. */
  guest_room_code: string | null
}

export type AuthStatus = 'loading' | 'authenticated' | 'anonymous'

export type RegisterInput = {
  username: string
  email: string
  password: string
}

export type AuthContextValue = {
  status: AuthStatus
  user: User | null
  login: (username: string, password: string) => Promise<void>
  register: (input: RegisterInput) => Promise<void>
  /** Joins the room as a new guest, replacing the current session. */
  joinAsGuest: (roomCode: string, displayName: string) => Promise<void>
  logout: () => Promise<void>
  /** Signs the user out if the backend no longer accepts their session. */
  checkSession: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside <AuthProvider>.')
  return value
}
