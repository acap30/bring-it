import { Navigate, Outlet, useLocation } from 'react-router'
import LoadingScreen from '../../components/common/LoadingScreen'
import { useAuth } from './authContext'

/**
 * For the login and register pages: logged-in users are sent on. A page that sends someone
 * to log in can pass router state: `returnTo` is where to go afterwards, and `resume` tells
 * that page to continue what the user was doing (e.g. entering a room).
 */
export function GuestOnly() {
  const { status } = useAuth()
  const { state } = useLocation()

  if (status === 'loading') return <LoadingScreen />
  if (status === 'authenticated') {
    return (
      <Navigate to={state?.returnTo ?? '/'} state={{ resume: state?.resume }} replace />
    )
  }
  return <Outlet />
}
