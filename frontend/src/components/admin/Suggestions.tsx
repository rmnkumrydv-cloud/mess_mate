import { useState } from 'react'
import { ApiError, type AdminApi } from '../../services/api'
import type { SuggestionAdmin } from '../../types/api'
import { formatTime } from './format'

interface Props {
  api: AdminApi
  suggestions: SuggestionAdmin[]
  onChanged: () => void
}

export function Suggestions({ api, suggestions, onChanged }: Props) {
  const [savingId, setSavingId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function markReviewed(id: number) {
    setSavingId(id)
    setError(null)
    try {
      await api.markReviewed(id)
      onChanged()
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : 'Something went wrong.')
    } finally {
      setSavingId(null)
    }
  }

  if (suggestions.length === 0) return <p>No suggestions yet.</p>
  return (
    <>
      <p className="mb-4 text-ink-soft">
        Reviewed means someone has read it. It does not mean it was accepted.
      </p>
      {error && (
        <p role="alert" className="mb-4 rounded-md bg-mirchi-pale px-3 py-2 text-mirchi">
          {error}
        </p>
      )}
      <ul className="max-w-3xl divide-y divide-wall-line rounded-lg border border-wall-line bg-white">
        {suggestions.map((s) => (
          <li key={s.id} className="flex flex-wrap items-center justify-between gap-x-6 px-4 py-3">
            <div className="min-w-0 flex-1 basis-64">
              <p className="break-words">{s.suggestion}</p>
              <p className="text-sm text-ink-soft">
                {formatTime(s.created_at)}
                {s.is_demo && ' (demo data)'}
              </p>
            </div>
            {s.status === 'reviewed' ? (
              <span className="text-enamel">Reviewed</span>
            ) : (
              <button
                type="button"
                disabled={savingId !== null}
                onClick={() => markReviewed(s.id)}
                className="min-h-11 rounded-md border border-enamel px-4 font-semibold text-enamel hover:bg-wall disabled:opacity-60"
              >
                {savingId === s.id ? 'Saving…' : 'Mark as reviewed'}
              </button>
            )}
          </li>
        ))}
      </ul>
    </>
  )
}
