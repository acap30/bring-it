import { useAuth } from '../auth/authContext'

// Placeholder for the M3 lobby.
function HomePage() {
  const { user, logout } = useAuth()

  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-2 bg-background text-foreground">
      <h1 className="text-5xl font-bold tracking-tight">Bringit</h1>
      <p className="text-muted">
        Logged in as <span className="font-medium text-foreground">{user?.username}</span>
      </p>
      <button
        type="button"
        onClick={() => void logout()}
        className="mt-6 rounded-md border border-border px-4 py-2 font-medium hover:bg-surface-hover"
      >
        Log out
      </button>
    </main>
  )
}

export default HomePage
