import { useState, type FormEvent } from 'react'
import { ApiError, type AdminApi } from '../../services/api'
import { copyFor, formatDay } from '../../services/copy'
import type { Issue, IssuesResponse } from '../../types/api'
import { SafetyAlerts } from './SafetyAlerts'

const copy = copyFor('en-IN')
const people = (n: number) => (n === 1 ? '1 person' : `${n} people`)

interface Props {
  api: AdminApi
  data: IssuesResponse
  onChanged: () => void
}

/** Complaints about the same dish at the same meal, as one thing to fix. */
export function Issues({ api, data, onChanged }: Props) {
  const open = data.issues.filter((issue) => issue.is_open)
  const closed = data.issues.length - open.length
  return (
    <>
      <SafetyAlerts alerts={data.alerts} language="en-IN" />
      <div className="grid items-start gap-8 lg:grid-cols-[1fr_18rem]">
        <section aria-label="Open issues">
          {open.length === 0 ? (
            <p>Nothing open from the last 7 days.</p>
          ) : (
            <ul className="divide-y divide-wall-line rounded-lg border border-wall-line bg-white">
              {open.map((issue) => (
                <IssueRow
                  key={issue.complaint_ids.join()}
                  issue={issue}
                  api={api}
                  onChanged={onChanged}
                />
              ))}
            </ul>
          )}
          {closed > 0 && (
            <p className="mt-3 text-ink-soft">
              {closed} resolved in the last 7 days. See the Complaints tab.
            </p>
          )}
        </section>

        <section aria-label="Dishes">
          <h2 className="mb-2 text-lg font-semibold">Dishes reported most</h2>
          <p className="mb-3 text-sm text-ink-soft">Last 30 days, demo data included.</p>
          {data.top_dishes.length === 0 ? (
            <p>No dish has been named yet.</p>
          ) : (
            <ol>
              {data.top_dishes.map((d) => (
                <li key={d.dish} className="border-t border-wall-line py-2">
                  <span className="font-semibold">{d.dish}</span>
                  <span className="block text-sm text-ink-soft">
                    {d.complaints} {d.complaints === 1 ? 'complaint' : 'complaints'} on {d.days}{' '}
                    {d.days === 1 ? 'day' : 'days'}
                  </span>
                </li>
              ))}
            </ol>
          )}

          <h2 className="mt-8 mb-2 text-lg font-semibold">Dishes liked most</h2>
          {data.liked_dishes.length === 0 ? (
            <p>No praise yet.</p>
          ) : (
            <ol>
              {data.liked_dishes.map((d) => (
                <li key={d.dish} className="border-t border-wall-line py-2">
                  <span className="font-semibold">{d.dish}</span>
                  <span className="block text-sm text-ink-soft">
                    Liked {d.times === 1 ? 'once' : `${d.times} times`}
                  </span>
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>
    </>
  )
}

function IssueRow({ issue, api, onChanged }: { issue: Issue } & Omit<Props, 'data'>) {
  const [note, setNote] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const waiting = issue.unanswered_ids.length > 0

  async function reply(status: 'in_progress' | 'resolved') {
    setSaving(true)
    setError(null)
    try {
      await api.replyToIssue(
        status === 'resolved'
          ? { complaint_ids: issue.complaint_ids, status }
          : { complaint_ids: issue.unanswered_ids, note: note.trim(), status },
      )
      setNote('')
      onChanged()
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : 'Something went wrong.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <li className="grid gap-x-5 gap-y-3 px-5 py-4 sm:grid-cols-[5.5rem_1fr]">
      <p className="flex items-baseline gap-2 sm:block">
        <span className={`text-4xl leading-none font-bold ${issue.priority === 'high' ? 'text-mirchi' : ''}`}>
          {issue.people}
        </span>{' '}
        <span className="sm:block">{issue.people === 1 ? 'person' : 'people'}</span>
      </p>
      <div className="min-w-0">
        <h2 className="text-xl leading-snug font-semibold">
          {issue.dish ?? copy.categories[issue.category]}
          {issue.priority === 'high' && <span className="text-mirchi"> (high priority)</span>}
        </h2>
        <p className="text-ink-soft">
          {[
            issue.dish && copy.categories[issue.category],
            issue.meal_type && copy.meals[issue.meal_type],
            formatDay(issue.incident_date, 'en-IN'),
            issue.is_demo && 'demo data',
          ]
            .filter(Boolean)
            .join(', ')}
        </p>
        <ul className="mt-2">
          {issue.quotes.map((quote) => (
            <li key={quote} className="break-words">
              “{quote}”
            </li>
          ))}
        </ul>
        {issue.last_note && (
          <p className="mt-2">
            <span className="text-ink-soft">Last answer:</span> {issue.last_note}
          </p>
        )}

        {waiting && (
          <form
            onSubmit={(event: FormEvent) => {
              event.preventDefault()
              if (note.trim().length > 1) void reply('in_progress')
            }}
            className="mt-3 flex flex-wrap gap-3"
          >
            <input
              value={note}
              onChange={(event) => setNote(event.target.value)}
              maxLength={500}
              aria-label={`Answer for ${people(issue.unanswered_people)}`}
              placeholder="What are you doing about it?"
              className="min-h-12 min-w-0 flex-1 basis-56 rounded-md border border-ink-soft px-3 placeholder:text-ink-soft"
            />
            <button
              type="submit"
              disabled={saving || note.trim().length < 2}
              className="min-h-12 rounded-md bg-enamel px-5 font-semibold text-white hover:bg-enamel-deep disabled:opacity-60"
            >
              Answer {people(issue.unanswered_people)}
            </button>
          </form>
        )}
        {issue.can_resolve && (
          <button
            type="button"
            disabled={saving}
            onClick={() => reply('resolved')}
            className="mt-3 min-h-11 rounded-md border border-enamel px-4 font-semibold text-enamel hover:bg-wall disabled:opacity-60"
          >
            Mark as resolved
          </button>
        )}
        {error && (
          <p role="alert" className="mt-2 rounded-md bg-mirchi-pale px-3 py-2 text-mirchi">
            {error}
          </p>
        )}
      </div>
    </li>
  )
}
