import { useEffect, useState } from 'react'

type CopyButtonProps = {
  text: string
  /** What is copied, for screen readers, e.g. "room code". */
  label: string
}

const FEEDBACK_MS = 2000

function CopyButton({ text, label }: CopyButtonProps) {
  const [result, setResult] = useState<'copied' | 'failed' | null>(null)

  useEffect(() => {
    if (!result) return
    const timer = setTimeout(() => setResult(null), FEEDBACK_MS)
    return () => clearTimeout(timer)
  }, [result])

  async function handleCopy() {
    try {
      // Browsers only allow this on HTTPS or localhost; elsewhere it throws.
      await navigator.clipboard.writeText(text)
      setResult('copied')
    } catch {
      setResult('failed')
    }
  }

  return (
    <div className="flex items-center gap-2">
      <span role="status" className={result === 'failed' ? 'text-sm text-danger' : 'sr-only'}>
        {result === 'failed' && 'Copy failed. Select the text instead.'}
        {result === 'copied' && 'Copied.'}
      </span>
      <button
        type="button"
        onClick={() => void handleCopy()}
        aria-label={`Copy ${label}`}
        className="btn-secondary"
      >
        {result === 'copied' ? 'Copied' : 'Copy'}
      </button>
    </div>
  )
}

export default CopyButton
