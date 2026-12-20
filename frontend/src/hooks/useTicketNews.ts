import { useEffect } from 'react'
import { api } from '../services/api'
import { loadLocal, savedTickets, saveLocal } from '../services/storage'
import type { ComplaintPublic } from '../types/api'
import { useLatest } from './useLatest'

const CHECK_MS = 12_000
const SEEN = 'messmate.seen'

const stateOf = (ticket: ComplaintPublic) => `${ticket.status}|${ticket.admin_note ?? ''}`

/** Note that the student has seen this ticket as it is now. */
export function markSeen(ticket: ComplaintPublic) {
  const seen = loadLocal<Record<string, string>>(SEEN, {})
  saveLocal(SEEN, { ...seen, [ticket.ticket_code]: stateOf(ticket) })
}

/** Watches this device's own tickets and reports one when the mess changes it. */
export function useTicketNews(free: boolean, onNews: (ticket: ComplaintPublic) => void) {
  const latest = useLatest({ free, onNews })

  useEffect(() => {
    async function check() {
      if (document.hidden || !latest.current.free) return
      for (const code of savedTickets().slice(0, 5)) {
        const ticket = await api.complaint(code).catch(() => null) // try again next time
        if (!ticket) continue
        const before = loadLocal<Record<string, string>>(SEEN, {})[code]
        if (before === stateOf(ticket)) continue
        if (before === undefined) {
          markSeen(ticket)
          continue
        }
        if (!latest.current.free) return // a conversation started meanwhile; keep the news
        markSeen(ticket)
        latest.current.onNews(ticket)
        return // one at a time
      }
    }
    void check()
    const timer = window.setInterval(check, CHECK_MS)
    return () => window.clearInterval(timer)
  }, [latest])
}
