import { useState } from 'react'
import { markSeen } from '../../hooks/useTicketNews'
import { api, ApiError } from '../../services/api'
import { errorText, formatDay, type Copy } from '../../services/copy'
import type { ComplaintPublic, Language } from '../../types/api'

interface Props {
  ticket: ComplaintPublic
  isNew: boolean
  copy: Copy
  language: Language
}

/** A mess coupon. Every value on it comes from the backend's response. */
export function TicketCard({ ticket: initial, isNew, copy, language }: Props) {
  const [ticket, setTicket] = useState(initial)
  const [checking, setChecking] = useState(false)
  const [errorCode, setErrorCode] = useState<string | null>(null)

  async function refresh() {
    setChecking(true)
    setErrorCode(null)
    try {
      const current = await api.complaint(ticket.ticket_code)
      setTicket(current)
      markSeen(current)
    } catch (error) {
      setErrorCode(error instanceof ApiError ? error.code : 'server_error')
    } finally {
      setChecking(false)
    }
  }

  const facts: [string, string][] = [
    [copy.status, copy.statuses[ticket.status]],
    [copy.priority, copy.priorities[ticket.priority]],
    [copy.category, copy.categories[ticket.category]],
    [copy.when, formatDay(ticket.incident_date, language)],
  ]
  if (ticket.meal_type) facts.push([copy.meal, copy.meals[ticket.meal_type]])
  if (ticket.dish) facts.push([copy.dish, ticket.dish])

  return (
    <section aria-label={copy.ticket} className={`coupon-edge max-w-md bg-coupon px-5 pt-5 pb-4 text-ink ${isNew ? 'print-out' : ''}`}>
      <h3>{copy.ticket}</h3>
      <p
        translate="no"
        className="border-b-2 border-dashed border-coupon-line pb-2 text-4xl font-bold tracking-wide select-all"
      >
        {ticket.ticket_code}
      </p>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-2 pt-3">
        {facts.map(([label, value]) => (
          <div key={label}>
            <dt className="text-sm leading-tight">{label}</dt>
            <dd className="leading-snug font-semibold">{value}</dd>
          </div>
        ))}
      </dl>
      {ticket.others_reporting > 0 && (
        <p className="mt-3 font-semibold">{copy.others(ticket.others_reporting)}</p>
      )}
      {ticket.admin_note && (
        <p className="mt-3 border-t border-coupon-line pt-2">
          <span className="block text-sm">{copy.note}</span>
          <span className="font-semibold">{ticket.admin_note}</span>
        </p>
      )}
      {isNew && <p className="mt-3 text-sm">{copy.keepCode}</p>}
      <button
        type="button"
        onClick={refresh}
        disabled={checking}
        className="mt-2 min-h-11 font-semibold underline underline-offset-4 disabled:opacity-60"
      >
        {checking ? copy.processing : copy.refresh}
      </button>
      {errorCode && (
        <p role="alert" className="font-semibold text-mirchi">
          {errorText(copy, errorCode)}
        </p>
      )}
    </section>
  )
}
