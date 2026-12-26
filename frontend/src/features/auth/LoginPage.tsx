import { useState, type SubmitEvent } from 'react'
import { Link, useLocation } from 'react-router'
import TextField from '../../components/common/TextField'
import { ApiError } from '../../lib/api'
import { useAuth } from './authContext'
import { validateLogin, type LoginValues } from './validation'

type Field = keyof LoginValues

const INITIAL_VALUES: LoginValues = { username: '', password: '' }

function LoginPage() {
  const { login } = useAuth()
  // Where to go after logging in (see GuestOnly); passed on if the user registers instead.
  const { state } = useLocation()
  const [values, setValues] = useState(INITIAL_VALUES)
  const [touched, setTouched] = useState<Partial<Record<Field, boolean>>>({})
  const [submitted, setSubmitted] = useState(false)
  const [pending, setPending] = useState(false)
  const [serverError, setServerError] = useState<string | null>(null)

  const errors = validateLogin(values)
  const visibleError = (field: Field) =>
    submitted || touched[field] ? errors[field] : undefined

  const fieldProps = (field: Field) => ({
    name: field,
    value: values[field],
    onChange: (value: string) => setValues((current) => ({ ...current, [field]: value })),
    onBlur: () => setTouched((current) => ({ ...current, [field]: true })),
    error: visibleError(field),
  })

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitted(true)
    if (pending || Object.keys(errors).length > 0) return

    setPending(true)
    setServerError(null)
    try {
      // On success GuestOnly redirects.
      await login(values.username, values.password)
    } catch (error) {
      setServerError(error instanceof ApiError ? error.message : 'Something went wrong.')
      setPending(false)
    }
  }

  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 bg-background px-4 text-foreground">
      <div className="text-center">
        <h1 className="text-5xl font-bold tracking-tight">Bringit</h1>
        <p className="mt-2 text-muted">Find it. Show it. Win the round.</p>
      </div>
      <form
        noValidate
        onSubmit={handleSubmit}
        className="flex w-full max-w-sm flex-col gap-4 rounded-xl border border-border bg-surface/60 p-6"
      >
        <h2 className="text-2xl font-bold">Log in</h2>

        <TextField label="Username" autoComplete="username" {...fieldProps('username')} />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          {...fieldProps('password')}
        />

        {serverError && (
          <p role="alert" className="rounded-md bg-danger/10 px-3 py-2 text-sm text-danger">
            {serverError}
          </p>
        )}

        <button
          type="submit"
          disabled={pending}
          className="rounded-md bg-primary px-4 py-2 font-medium hover:bg-primary-hover disabled:cursor-not-allowed disabled:opacity-60"
        >
          {pending ? 'Logging in…' : 'Log in'}
        </button>

        <p className="text-center text-sm text-muted">
          No account yet?{' '}
          <Link to="/register" state={state} className="text-accent hover:underline">
            Register
          </Link>
        </p>
      </form>
    </main>
  )
}

export default LoginPage
