import { useState, type SubmitEvent } from 'react'
import { Link, useLocation } from 'react-router'
import TextField from '../../components/common/TextField'
import { ApiError } from '../../lib/api'
import { useAuth } from './authContext'
import PasswordStrengthBar from './PasswordStrengthBar'
import { validateRegister, type RegisterValues } from './validation'

type Field = keyof RegisterValues

const INITIAL_VALUES: RegisterValues = {
  username: '',
  email: '',
  password: '',
  confirmPassword: '',
}

function RegisterPage() {
  const { register } = useAuth()
  // Where to go after registering (see GuestOnly); passed on if the user logs in instead.
  const { state } = useLocation()
  const [values, setValues] = useState(INITIAL_VALUES)
  const [touched, setTouched] = useState<Partial<Record<Field, boolean>>>({})
  const [submitted, setSubmitted] = useState(false)
  const [pending, setPending] = useState(false)
  const [serverError, setServerError] = useState<string | null>(null)

  const errors = validateRegister(values)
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
      // Registering also logs in; GuestOnly then redirects.
      await register({
        username: values.username,
        email: values.email,
        password: values.password,
      })
    } catch (error) {
      setServerError(error instanceof ApiError ? error.message : 'Something went wrong.')
      setPending(false)
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-background px-4 text-foreground">
      <form
        noValidate
        onSubmit={handleSubmit}
        className="flex w-full max-w-sm flex-col gap-4 rounded-xl border border-border bg-surface/60 p-6"
      >
        <h1 className="text-2xl font-bold">Create an account</h1>

        <TextField label="Username" autoComplete="username" {...fieldProps('username')} />
        <TextField label="Email" type="email" autoComplete="email" {...fieldProps('email')} />
        <TextField
          label="Password"
          type="password"
          autoComplete="new-password"
          {...fieldProps('password')}
        >
          <PasswordStrengthBar password={values.password} />
        </TextField>
        <TextField
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          {...fieldProps('confirmPassword')}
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
          {pending ? 'Creating account…' : 'Register'}
        </button>

        <p className="text-center text-sm text-muted">
          Already have an account?{' '}
          <Link to="/login" state={state} className="text-accent hover:underline">
            Log in
          </Link>
        </p>
      </form>
    </main>
  )
}

export default RegisterPage
