import { Link } from 'react-router'

function HomePage() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-2 bg-background text-foreground">
      <h1 className="text-5xl font-bold tracking-tight">Bringit</h1>
      <p className="text-muted">Find it. Show it. Win the round.</p>
      <div className="mt-6 flex gap-3">
        <Link
          to="/login"
          className="rounded-md bg-primary px-4 py-2 font-medium hover:bg-primary-hover"
        >
          Log in
        </Link>
        <Link
          to="/register"
          className="rounded-md border border-border px-4 py-2 font-medium hover:bg-surface-hover"
        >
          Register
        </Link>
      </div>
    </main>
  )
}

export default HomePage
