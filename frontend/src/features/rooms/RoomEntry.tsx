import { useState, type SubmitEvent } from 'react'
import { Link, useNavigate } from 'react-router'
import TextField from '../../components/common/TextField'
import { ApiError } from '../../lib/api'
import { useAuth } from '../auth/authContext'
import { validateDisplayName } from '../auth/validation'

type RoomEntryProps = {
  code: string
  entering: boolean
  onEnter: () => void
}

/** Asks a visitor who isn't in the room how they want to enter it. */
function RoomEntry({ code, entering, onEnter }: RoomEntryProps) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [guestFormOpen, setGuestFormOpen] = useState(false)
  // After logging in or registering, the user comes back and enters without being asked again.
  const loginState = { returnTo: `/room/${encodeURIComponent(code)}`, resume: true }

  const hasAccount = user !== null && !user.is_guest
  // A guest who left this room comes back as the same guest. A guest of another room can't
  // enter with that session, so they get the same options as someone who isn't logged in.
  const isReturningGuest = user !== null && user.is_guest && user.guest_room_code === code
  const canEnterAsUser = hasAccount || isReturningGuest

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

        {canEnterAsUser && (
          <button type="button" onClick={onEnter} disabled={entering} className="btn-primary">
            {entering ? 'Entering…' : `Enter as @${user.username}`}
          </button>
        )}

        {hasAccount ? (
          <button
            type="button"
            onClick={handleUseAnotherAccount}
            disabled={entering}
            className="btn-secondary"
          >
            Use another account
          </button>
        ) : (
          <Link
            to="/login"
            state={loginState}
            className={canEnterAsUser ? 'btn-secondary' : 'btn-primary'}
          >
            Log in
          </Link>
        )}

        {!isReturningGuest &&
          (guestFormOpen ? (
            <GuestForm code={code} />
          ) : (
            <button
              type="button"
              onClick={() => setGuestFormOpen(true)}
              disabled={entering}
              className="btn-secondary"
            >
              Enter as guest
            </button>
          ))}
      </div>

      <Link to="/" className="text-sm text-accent hover:underline">
        Back to home
      </Link>
    </main>
  )
}

function GuestForm({ code }: { code: string }) {
  const { user, joinAsGuest } = useAuth()
  const [displayName, setDisplayName] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [pending, setPending] = useState(false)
  const [serverError, setServerError] = useState<string | null>(null)

  const nameError = validateDisplayName(displayName)

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitted(true)
    if (pending || nameError) return

    setPending(true)
    setServerError(null)
    try {
      // On success the user changes, and RoomPage shows the room.
      await joinAsGuest(code, displayName.trim())
    } catch (error) {
      setServerError(error instanceof ApiError ? error.message : 'Something went wrong.')
      setPending(false)
    }
  }

  return (
    <form
      noValidate
      onSubmit={handleSubmit}
      className="flex flex-col gap-4 border-t border-border pt-4 text-left"
    >
      <TextField
        label="Display name"
        name="displayName"
        autoComplete="off"
        value={displayName}
        onChange={setDisplayName}
        error={submitted ? nameError : undefined}
      />
      {user && !user.is_guest && (
        <p className="text-sm text-muted">You'll be logged out of @{user.username}.</p>
      )}
      {serverError && (
        <p role="alert" className="rounded-md bg-danger/10 px-3 py-2 text-sm text-danger">
          {serverError}
        </p>
      )}
      <button type="submit" disabled={pending} className="btn-primary">
        {pending ? 'Entering…' : 'Enter as guest'}
      </button>
    </form>
  )
}

export default RoomEntry
