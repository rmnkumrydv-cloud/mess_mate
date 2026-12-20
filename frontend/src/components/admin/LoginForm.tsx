import { useState, type FormEvent } from 'react'
import { adminApi, ApiError } from '../../services/api'

interface Props {
  title: string
  onLogin: (token: string) => void
}

export function LoginForm({ title, onLogin }: Props) {
  const [token, setToken] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [checking, setChecking] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setChecking(true)
    setError(null)
    try {
      await adminApi(token.trim()).overview() // the server decides, not this page
      onLogin(token.trim())
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : 'Something went wrong.')
      setChecking(false)
    }
  }

  return (
    <main className="mx-auto w-full max-w-sm px-4 pt-[18vh]">
      <h1 className="text-3xl font-bold">{title}</h1>
      <form onSubmit={submit} className="mt-6">
        <label htmlFor="token" className="mb-1 block">
          Admin token
        </label>
        <input
          id="token"
          type="password"
          value={token}
          onChange={(event) => setToken(event.target.value)}
          autoComplete="current-password"
          className="min-h-12 w-full rounded-md border border-ink-soft bg-white px-3"
        />
        <p className="mt-1 text-sm text-ink-soft">The ADMIN_TOKEN value set on the server.</p>
        {error && (
          <p role="alert" className="mt-3 rounded-md bg-mirchi-pale px-3 py-2 text-mirchi">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={checking || !token.trim()}
          className="mt-4 min-h-12 w-full rounded-md bg-enamel font-semibold text-white hover:bg-enamel-deep disabled:opacity-60"
        >
          {checking ? 'Checking…' : 'Sign in'}
        </button>
      </form>
    </main>
  )
}
