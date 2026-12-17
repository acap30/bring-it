import { getPasswordStrength, type PasswordStrength } from './validation'

const LEVELS: Record<PasswordStrength, { filled: number; label: string; color: string }> = {
  low: { filled: 1, label: 'Low', color: 'bg-danger' },
  medium: { filled: 2, label: 'Medium', color: 'bg-warning' },
  high: { filled: 3, label: 'High', color: 'bg-success' },
}

function PasswordStrengthBar({ password }: { password: string }) {
  if (!password) return null

  const { filled, label, color } = LEVELS[getPasswordStrength(password)]

  return (
    <div className="flex items-center gap-2" aria-live="polite">
      <div className="flex flex-1 gap-1">
        {[1, 2, 3].map((segment) => (
          <div
            key={segment}
            className={`h-1.5 flex-1 rounded-full ${segment <= filled ? color : 'bg-border'}`}
          />
        ))}
      </div>
      <span className="w-16 text-right text-xs text-muted">{label}</span>
    </div>
  )
}

export default PasswordStrengthBar
