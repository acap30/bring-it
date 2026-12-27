import { useState } from 'react'
import { useNavigate } from 'react-router'
import GuestBadge from '../../components/common/GuestBadge'
import { ApiError } from '../../lib/api'
import { useAuth } from '../auth/authContext'
import CopyButton from './CopyButton'
import { leaveRoom, type Room } from './roomsApi'

/** The room as its members see it. */
function RoomView({ room }: { room: Room }) {
  const { user, checkSession } = useAuth()
  const navigate = useNavigate()
  const [leaving, setLeaving] = useState(false)
  const [leaveError, setLeaveError] = useState<string | null>(null)

  const isHost = room.players.some(
    (player) => player.is_host && player.user_id === user?.id,
  )

  async function handleLeave() {
    setLeaving(true)
    setLeaveError(null)
    try {
      await leaveRoom(room.code)
      navigate('/', { replace: true })
      // If the guest was the last player, the room and their session have just ended.
      if (user?.is_guest) void checkSession()
    } catch (error) {
      setLeaveError(error instanceof ApiError ? error.message : 'Something went wrong.')
      setLeaving(false)
    }
  }

  return (
    <main className="min-h-screen bg-background px-4 py-8 text-foreground">
      <div className="mx-auto flex max-w-2xl flex-col gap-6">
        <header className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <h1 className="text-3xl font-bold tracking-tight wrap-break-word">
              {room.name}
            </h1>
            <p className="mt-1 text-muted">
              Room code: <span className="font-mono text-foreground">{room.code}</span>
            </p>
          </div>
          <button
            type="button"
            onClick={() => void handleLeave()}
            disabled={leaving}
            className="btn-secondary"
          >
            {leaving ? 'Leaving…' : 'Leave room'}
          </button>
        </header>

        {leaveError && (
          <p
            role="alert"
            className="rounded-md bg-danger/10 px-3 py-2 text-sm text-danger"
          >
            {leaveError}
          </p>
        )}

        {isHost && (
          <section className="form-card">
            <h2 className="text-xl font-bold">Invite players</h2>
            <ShareRow label="Room code" text={room.code} />
            <ShareRow
              label="Room link"
              text={`${window.location.origin}/room/${room.code}`}
            />
          </section>
        )}

        <section className="form-card">
          <h2 className="text-xl font-bold">
            Players{' '}
            <span className="font-normal text-muted">
              {room.players.length}/{room.max_players}
            </span>
          </h2>
          <ul className="flex flex-col gap-2">
            {room.players.map((player) => (
              <li
                key={player.user_id}
                className="flex items-center justify-between gap-4 rounded-md bg-surface px-3 py-2"
              >
                <span className="min-w-0 wrap-break-word">
                  {player.display_name}{' '}
                  {/* Display names can repeat in a room; usernames can't. */}
                  <span className="text-sm text-muted">@{player.username}</span>
                  {player.user_id === user?.id && (
                    <span className="text-muted"> (you)</span>
                  )}
                </span>
                <span className="flex items-center gap-2">
                  {player.is_guest && <GuestBadge />}
                  {player.is_host && (
                    <span className="text-sm font-medium text-accent">Host</span>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </main>
  )
}

function ShareRow({ label, text }: { label: string; text: string }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3">
      <div className="min-w-0">
        <p className="text-sm text-muted">{label}</p>
        <p className="font-mono break-all">{text}</p>
      </div>
      <CopyButton text={text} label={label.toLowerCase()} />
    </div>
  )
}

export default RoomView
