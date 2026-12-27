// Client-side checks for UX only. The backend validates everything again.

export type RegisterValues = {
  username: string
  email: string
  password: string
  confirmPassword: string
}

export type LoginValues = {
  username: string
  password: string
}

export type FieldErrors<T> = Partial<Record<keyof T, string>>

export type PasswordStrength = 'low' | 'medium' | 'high'

// Mirrors backend/app/domain/users.py.
const USERNAME_PATTERN = /^[A-Za-z0-9_-]+$/
const PASSWORD_MAX_LENGTH = 128
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const LETTER = /[A-Za-z]/
const NUMBER = /[0-9]/
const SPECIAL = /[^A-Za-z0-9\s]/
// Python's str.isalpha() counts any Unicode letter, so "not a letter" is \P{L}.
const NON_LETTER = /\P{L}/u

export function validateUsername(value: string): string | undefined {
  return validateName(value, 'Username')
}

/** The name a guest picks: same rules as a username, but it doesn't have to be unique. */
export function validateDisplayName(value: string): string | undefined {
  return validateName(value, 'Display name')
}

function validateName(value: string, label: string): string | undefined {
  const name = value.trim()
  if (!name) return `${label} is required.`
  if (name.length < 3 || name.length > 32) return `${label} must be 3–32 characters.`
  if (!USERNAME_PATTERN.test(name)) {
    return 'Use only letters, numbers, underscores and hyphens.'
  }
}

export function validateEmail(value: string): string | undefined {
  const email = value.trim()
  if (!email) return 'Email is required.'
  if (email.length > 254 || !EMAIL_PATTERN.test(email)) {
    return 'Enter a valid email address.'
  }
}

export function validatePassword(value: string): string | undefined {
  if (!value) return 'Password is required.'
  if (value.length < 8) return 'Password must be at least 8 characters.'
  if (value.length > PASSWORD_MAX_LENGTH) {
    return `Password must be at most ${PASSWORD_MAX_LENGTH} characters.`
  }
  if (!NON_LETTER.test(value)) {
    return 'Password must contain a number or a special character.'
  }
}

export function validateConfirmPassword(
  password: string,
  confirmPassword: string,
): string | undefined {
  if (!confirmPassword) return 'Confirm your password.'
  if (password !== confirmPassword) return 'Passwords do not match.'
}

export function getPasswordStrength(password: string): PasswordStrength {
  if (validatePassword(password)) return 'low'
  const isStrong =
    password.length >= 12 &&
    LETTER.test(password) &&
    NUMBER.test(password) &&
    SPECIAL.test(password)
  return isStrong ? 'high' : 'medium'
}

function withoutEmpty<T>(errors: FieldErrors<T>): FieldErrors<T> {
  return Object.fromEntries(
    Object.entries(errors).filter(([, message]) => message),
  ) as FieldErrors<T>
}

export function validateRegister(values: RegisterValues): FieldErrors<RegisterValues> {
  return withoutEmpty({
    username: validateUsername(values.username),
    email: validateEmail(values.email),
    password: validatePassword(values.password),
    confirmPassword: validateConfirmPassword(values.password, values.confirmPassword),
  })
}

export function validateLogin(values: LoginValues): FieldErrors<LoginValues> {
  return withoutEmpty({
    username: values.username.trim() ? undefined : 'Username is required.',
    password: values.password ? undefined : 'Password is required.',
  })
}
