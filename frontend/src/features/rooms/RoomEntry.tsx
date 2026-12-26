import { Link, useNavigate } from 'react-router'
import { useAuth } from '../auth/authContext'

type RoomEntryProps = {
  code: string
  entering: boolean
  onEnter: () => void
}

/** Asks a visitor who isn't in the room how they want to enter it. */
function RoomEntry({ code, entering, onEnter }: RoomEntryProps) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  // After logging in or registering, the user comes back and enters without being asked again.
  const loginState = { returnTo: `/room/${encodeURIComponent(code)}`, resume: true }

  function handleUseAnotherAccount() {
    void logout()
    navigate('/login', { state: loginState })
  }

  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background px-4 text-foreground">
      <div className="form-card w-full max-w-sm text-center">
        <div>
          <h1 className="text-2xl font-bold">Enter room</h1>
          <p className="mt-1 font-mono break-all text-muted">{code}</p>
        </div>

        {user ? (
          <>
            <button type="button" onClick={onEnter} disabled={entering} className="btn-primary">
              {entering ? 'Entering…' : `Enter as @${user.username}`}
            </button>
            <button
              type="button"
              onClick={handleUseAnotherAccount}
              disabled={entering}
              className="btn-secondary"
            >
              Use another account
            </button>
          </>
        ) : (
          <>
            <Link to="/login" state={loginState} className="btn-primary">
              Log in
            </Link>
          </>
        )}

        {/* Enabled in M3b. */}
        <button type="button" disabled className="btn-secondary">
          Enter as guest (coming soon)
        </button>
      </div>

      <Link to="/" className="text-sm text-accent hover:underline">
        Back to home
      </Link>
    </main>
  )
}

export default RoomEntry
