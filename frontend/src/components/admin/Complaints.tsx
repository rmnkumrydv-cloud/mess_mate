import { useState } from 'react'
import { copyFor } from '../../services/copy'
import type { AdminApi } from '../../services/api'
import type { ComplaintAdmin, Overview } from '../../types/api'
import { ComplaintDialog } from './ComplaintDialog'
import { formatTime } from './format'

type Filter = 'all' | 'new' | 'acknowledged' | 'in_progress' | 'resolved' | 'high'

const copy = copyFor('en-IN')

interface Props {
  api: AdminApi
  overview: Overview
  complaints: ComplaintAdmin[]
  onChanged: () => void
}

export function Complaints({ api, overview, complaints, onChanged }: Props) {
  const [filter, setFilter] = useState<Filter>('all')
  const [openId, setOpenId] = useState<number | null>(null)
  const open = complaints.find((c) => c.id === openId)

  // The counts come from the backend and double as the table's filter.
  const filters: [Filter, string, number][] = [
    ['all', 'All complaints', overview.total_complaints],
    ['new', 'New', overview.new],
    ['acknowledged', 'Acknowledged', overview.acknowledged],
    ['in_progress', 'In progress', overview.in_progress],
    ['resolved', 'Resolved', overview.resolved],
    ['high', 'High priority', overview.high_priority],
  ]
  const rows = complaints.filter((c) =>
    filter === 'all' ? true : filter === 'high' ? c.priority === 'high' : c.status === filter,
  )

  return (
    <>
      <div
        role="group"
        aria-label="Filter complaints"
        className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-wall-line bg-wall-line sm:grid-cols-3 lg:grid-cols-6"
      >
        {filters.map(([key, label, count]) => (
          <button
            key={key}
            type="button"
            aria-pressed={filter === key}
            onClick={() => setFilter(key)}
            className="flex items-center justify-between gap-2 bg-white px-3 pt-3 pb-2 text-left hover:bg-wall focus-visible:-outline-offset-4 aria-pressed:bg-enamel aria-pressed:text-white"
          >
            <span>{label}</span>
            <span
              className={`text-2xl font-bold ${
                key === 'high' && count > 0 && filter !== 'high' ? 'text-mirchi' : ''
              }`}
            >
              {count}
            </span>
          </button>
        ))}
      </div>

      {rows.length === 0 ? (
        <p className="mt-6">
          {filter === 'all'
            ? 'No complaints yet. They appear here as soon as a student confirms one.'
            : 'No complaints match this filter.'}
        </p>
      ) : (
        <div className="mt-4 overflow-x-auto rounded-lg border border-wall-line bg-white">
          <table className="w-full min-w-[56rem] text-left">
            <thead className="border-b border-wall-line text-ink-soft">
              <tr>
                {/* Status and priority come early so they are visible on a phone. */}
                {['Ticket', 'Status', 'Priority', 'Description', 'About', 'Meal', 'Received'].map(
                  (heading) => (
                    <th key={heading} scope="col" className="px-4 py-2 font-medium">
                      {heading}
                    </th>
                  ),
                )}
              </tr>
            </thead>
            <tbody>
              {rows.map((c) => (
                <tr
                  key={c.id}
                  className="border-b border-wall-line align-top last:border-0 hover:bg-wall"
                >
                  <td className="px-4 py-1 whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => setOpenId(c.id)}
                      className="min-h-11 font-semibold text-enamel underline underline-offset-4"
                    >
                      {c.ticket_code}
                    </button>
                    {c.is_demo && <span className="block pb-2 text-sm text-ink-soft">Demo data</span>}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">{copy.statuses[c.status]}</td>
                  <td className="px-4 py-3">
                    {c.priority === 'high' ? (
                      <strong className="text-mirchi">High</strong>
                    ) : (
                      'Normal'
                    )}
                  </td>
                  <td className="max-w-sm px-4 py-3">
                    <span className="line-clamp-2">{c.description}</span>
                  </td>
                  <td className="px-4 py-3">{copy.categories[c.category]}</td>
                  <td className="px-4 py-3">{c.meal_type ? copy.meals[c.meal_type] : 'Not given'}</td>
                  <td className="px-4 py-3 whitespace-nowrap">{formatTime(c.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {open && (
        <ComplaintDialog
          key={open.id}
          api={api}
          complaint={open}
          onClose={() => setOpenId(null)}
          onSaved={() => {
            setOpenId(null)
            onChanged()
          }}
        />
      )}
    </>
  )
}
