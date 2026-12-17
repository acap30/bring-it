import { createContext, useContext } from 'react'

export type User = {
  id: number
  username: string
  email: string
  created_at: string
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
  logout: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside <AuthProvider>.')
  return value
}
