import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router'
import LoadingScreen from '../../components/common/LoadingScreen'
import { ApiError } from '../../lib/api'
import { useAuth } from '../auth/authContext'
import RoomEntry from './RoomEntry'
import { getRoom, joinRoom, type Room } from './roomsApi'
import RoomView from './RoomView'

type View =
  | { kind: 'loading' }
  | { kind: 'entry' }
  | { kind: 'room'; room: Room }
  | { kind: 'error'; message: string }

function RoomPage() {
  const { roomCode = '' } = useParams()
  const { status, user } = useAuth()
  const location = useLocation()
  const code = roomCode.toUpperCase()

  if (status === 'loading') return <LoadingScreen />
  if (!user) return <RoomEntry code={code} entering={false} onEnter={() => {}} />
  return (
    // The key starts over when the room or the account changes.
    <LoggedInRoom
      key={`${code}:${user.id}`}
      code={code}
      // Set when the user came here by logging in from the entry screen.
      autoEnter={location.state?.resume === true}
    />
  )
}

function LoggedInRoom({ code, autoEnter }: { code: string; autoEnter: boolean }) {
  const [view, setView] = useState<View>({ kind: 'loading' })
  const [entering, setEntering] = useState(false)

  useEffect(() => {
    let cancelled = false
    void loadView(code, autoEnter).then((next) => {
      if (!cancelled) setView(next)
    })
    return () => {
      cancelled = true
    }
  }, [code, autoEnter])

  async function handleEnter() {
    setEntering(true)
    setView(await enterRoom(code))
    setEntering(false)
  }

  switch (view.kind) {
    case 'loading':
      return <LoadingScreen />
    case 'entry':
      return (
        <RoomEntry code={code} entering={entering} onEnter={() => void handleEnter()} />
      )
    case 'room':
      return <RoomView room={view.room} />
    case 'error':
      return <RoomError message={view.message} />
  }
}

/** Members go straight in; anyone else is asked first, unless they already chose to enter. */
async function loadView(code: string, autoEnter: boolean): Promise<View> {
  try {
    return { kind: 'room', room: await getRoom(code) }
  } catch (error) {
    const notAMember = error instanceof ApiError && error.status === 403
    if (!notAMember) return errorView(error)
    return autoEnter ? enterRoom(code) : { kind: 'entry' }
  }
}

async function enterRoom(code: string): Promise<View> {
  try {
    return { kind: 'room', room: await joinRoom(code) }
  } catch (error) {
    return errorView(error)
  }
}

function errorView(error: unknown): View {
  const message = error instanceof ApiError ? error.message : 'Something went wrong.'
  return { kind: 'error', message }
}

function RoomError({ message }: { message: string }) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 bg-background px-4 text-foreground">
      <p role="alert" className="text-center text-xl font-medium">
        {message}
      </p>
      <Link to="/" className="btn-primary">
        Back to home
      </Link>
    </main>
  )
}

export default RoomPage
