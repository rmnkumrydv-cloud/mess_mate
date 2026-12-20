import { useState, type FormEvent } from 'react'
import { ApiError, type AdminApi } from '../../services/api'
import { copyFor, formatDay } from '../../services/copy'
import type { ComplaintAdmin } from '../../types/api'
import { Dialog } from '../shared/Dialog'
import { formatTime } from './format'

const copy = copyFor('en-IN')

interface Props {
  api: AdminApi
  complaint: ComplaintAdmin
  onClose: () => void
  onSaved: () => void
}

export function ComplaintDialog({ api, complaint, onClose, onSaved }: Props) {
  const [status, setStatus] = useState(complaint.status)
  const [note, setNote] = useState(complaint.admin_note ?? '')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const unchanged = status === complaint.status && note === (complaint.admin_note ?? '')

  async function save(event: FormEvent) {
    event.preventDefault()
    setSaving(true)
    setError(null)
    try {
      await api.updateComplaint(complaint.id, { status, admin_note: note })
      onSaved()
    } catch (problem) {
      setError(problem instanceof ApiError ? problem.message : 'Something went wrong.')
      setSaving(false)
    }
  }

  const facts: [string, string][] = [
    ['About', copy.categories[complaint.category]],
    ['Priority', copy.priorities[complaint.priority]],
    ['Meal', complaint.meal_type ? copy.meals[complaint.meal_type] : 'Not given'],
    ['Happened on', formatDay(complaint.incident_date, 'en-IN')],
    ['Received', formatTime(complaint.created_at)],
    ['Last updated', formatTime(complaint.updated_at)],
  ]

  return (
    <Dialog title={complaint.ticket_code} closeLabel="Close" onClose={onClose}>
      <p className="text-lg leading-snug font-semibold break-words">{complaint.description}</p>
      {complaint.is_demo && <p className="text-ink-soft">Demo data, not a real complaint.</p>}
      <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3">
        {facts.map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm text-ink-soft">{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>

      <form onSubmit={save} className="mt-5 border-t border-wall-line pt-4">
        <label htmlFor="status" className="mb-1 block">
          Status
        </label>
        <select
          id="status"
          value={status}
          onChange={(event) => setStatus(event.target.value as ComplaintAdmin['status'])}
          className="min-h-12 w-full rounded-md border border-ink-soft bg-white px-3"
        >
          {/* The backend says which moves are allowed from here. */}
          {[complaint.status, ...complaint.allowed_statuses].map((option) => (
            <option key={option} value={option}>
              {copy.statuses[option]}
            </option>
          ))}
        </select>

        <label htmlFor="note" className="mt-4 mb-1 block">
          Note the student can read
        </label>
        <textarea
          id="note"
          value={note}
          onChange={(event) => setNote(event.target.value)}
          maxLength={500}
          rows={3}
          className="w-full rounded-md border border-ink-soft bg-white px-3 py-2"
        />
        {error && (
          <p role="alert" className="mt-2 rounded-md bg-mirchi-pale px-3 py-2 text-mirchi">
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={saving || unchanged}
          className="mt-3 min-h-12 rounded-md bg-enamel px-6 font-semibold text-white hover:bg-enamel-deep disabled:opacity-60"
        >
          {saving ? 'Saving…' : 'Save changes'}
        </button>
      </form>
    </Dialog>
  )
}
