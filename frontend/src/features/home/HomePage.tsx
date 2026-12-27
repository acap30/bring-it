import { useState, type SubmitEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import GuestBadge from '../../components/common/GuestBadge'
import TextField from '../../components/common/TextField'
import { ApiError } from '../../lib/api'
import { useAuth } from '../auth/authContext'
import { createRoom } from '../rooms/roomsApi'

const ROOM_NAME_MAX_LENGTH = 50

function HomePage() {
  const { status, user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  // Set when the user clicked "Create room", was sent to log in and is now back.
  const [openForm, setOpenForm] = useState<'create' | 'join' | null>(
    location.state?.resume ? 'create' : null,
  )

  // UX only: the backend rejects room creation by guests and without a login.
  const canCreateRoom = user !== null && !user.is_guest

  function handleCreateClick() {
    if (canCreateRoom) setOpenForm('create')
    else navigate('/login', { state: { returnTo: '/', resume: true } })
  }

  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <header className="flex min-h-16 items-center justify-end gap-4 px-6 py-3">
        {status === 'anonymous' && (
          <Link to="/login" className="btn-secondary">
            Log in
          </Link>
        )}
        {status === 'authenticated' && (
          <>
            <span className="text-muted">@{user?.username}</span>
            {user?.is_guest && <GuestBadge />}
            <button type="button" onClick={() => void logout()} className="btn-secondary">
              Log out
            </button>
          </>
        )}
      </header>

      <main className="flex flex-1 flex-col items-center justify-center gap-8 px-4 pb-16">
        <div className="max-w-md text-center">
          <h1 className="text-5xl font-bold tracking-tight">Bringit</h1>
          <p className="mt-2 text-lg font-medium">Find it. Show it. Win the round.</p>
          <p className="mt-2 text-muted">
            Everyone in the room gets the same object to find. The first to show it to
            their webcam wins the round.
          </p>
        </div>

        <div className="flex w-full max-w-sm flex-col gap-4">
          {/* Set by AuthProvider when a guest is sent here from their room's page. */}
          {status === 'anonymous' && location.state?.guestSessionOver && (
            <p role="status" className="form-card text-center">
              Your guest session is over: the room ended or the session expired.
            </p>
          )}

          <div className="grid grid-cols-2 gap-3">
            <button type="button" onClick={handleCreateClick} className="btn-primary">
              Create room
            </button>
            <button
              type="button"
              onClick={() => setOpenForm('join')}
              className="btn-secondary"
            >
              Join room
            </button>
          </div>

          {openForm === 'create' && canCreateRoom && <CreateRoomForm />}
          {openForm === 'join' && <JoinRoomForm />}
        </div>
      </main>
    </div>
  )
}

function CreateRoomForm() {
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [submitted, setSubmitted] = useState(false)
  const [pending, setPending] = useState(false)
  const [serverError, setServerError] = useState<string | null>(null)

  const nameError = validateRoomName(name)

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitted(true)
    if (pending || nameError) return

    setPending(true)
    setServerError(null)
    try {
      const room = await createRoom(name.trim())
      navigate(`/room/${room.code}`)
    } catch (error) {
      setServerError(error instanceof ApiError ? error.message : 'Something went wrong.')
      setPending(false)
    }
  }

  return (
    <form noValidate onSubmit={handleSubmit} className="form-card">
      <TextField
        label="Room name"
        name="roomName"
        autoComplete="off"
        value={name}
        onChange={setName}
        error={submitted ? nameError : undefined}
      />
      {serverError && (
        <p role="alert" className="rounded-md bg-danger/10 px-3 py-2 text-sm text-danger">
          {serverError}
        </p>
      )}
      <button type="submit" disabled={pending} className="btn-primary">
        {pending ? 'Creating…' : 'Create'}
      </button>
    </form>
  )
}

// Only opens the room page, like a share link. That page asks how to enter and shows
// errors such as an unknown code or a full room.
function JoinRoomForm() {
  const navigate = useNavigate()
  const [code, setCode] = useState('')
  const [submitted, setSubmitted] = useState(false)

  const normalizedCode = code.trim().toUpperCase()

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitted(true)
    if (normalizedCode) navigate(`/room/${encodeURIComponent(normalizedCode)}`)
  }

  return (
    <form noValidate onSubmit={handleSubmit} className="form-card">
      <TextField
        label="Room code"
        name="roomCode"
        autoComplete="off"
        value={code}
        onChange={setCode}
        error={submitted && !normalizedCode ? 'Room code is required.' : undefined}
      />
      <button type="submit" className="btn-primary">
        Continue
      </button>
    </form>
  )
}

function validateRoomName(value: string): string | undefined {
  const name = value.trim()
  if (!name) return 'Room name is required.'
  if (name.length > ROOM_NAME_MAX_LENGTH) {
    return `Room name must be at most ${ROOM_NAME_MAX_LENGTH} characters.`
  }
}

export default HomePage
