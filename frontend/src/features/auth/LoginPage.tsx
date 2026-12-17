import { useState, type SubmitEvent } from 'react'
import { Link } from 'react-router'
import TextField from '../../components/common/TextField'
import { validateLogin, type LoginValues } from './validation'

type Field = keyof LoginValues

const INITIAL_VALUES: LoginValues = { username: '', password: '' }

function LoginPage() {
  const [values, setValues] = useState(INITIAL_VALUES)
  const [touched, setTouched] = useState<Partial<Record<Field, boolean>>>({})
  const [submitted, setSubmitted] = useState(false)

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

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitted(true)
    if (Object.keys(errors).length > 0) return
    // The login request is added once the backend auth API exists.
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-4 text-foreground">
      <form
        noValidate
        onSubmit={handleSubmit}
        className="flex w-full max-w-sm flex-col gap-4 rounded-xl border border-border bg-surface/60 p-6"
      >
        <h1 className="text-2xl font-bold">Log in</h1>

        <TextField label="Username" autoComplete="username" {...fieldProps('username')} />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          {...fieldProps('password')}
        />

        <button
          type="submit"
          className="rounded-md bg-primary px-4 py-2 font-medium hover:bg-primary-hover"
        >
          Log in
        </button>

        <p className="text-center text-sm text-muted">
          No account yet?{' '}
          <Link to="/register" className="text-accent hover:underline">
            Register
          </Link>
        </p>
      </form>
    </main>
  )
}

export default LoginPage
