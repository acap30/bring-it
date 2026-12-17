import { Navigate, Outlet } from 'react-router'
import { useAuth } from './authContext'

// UX only: the backend rejects unauthenticated requests on its own.

function SessionLoading() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-background text-muted">
      Loading…
    </main>
  )
}

export function RequireAuth() {
  const { status } = useAuth()
  if (status === 'loading') return <SessionLoading />
  if (status === 'anonymous') return <Navigate to="/login" replace />
  return <Outlet />
}

export function GuestOnly() {
  const { status } = useAuth()
  if (status === 'loading') return <SessionLoading />
  if (status === 'authenticated') return <Navigate to="/" replace />
  return <Outlet />
}
