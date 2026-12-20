import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import { api, ApiError } from '../services/api'
import { loadLocal, loadTab, rememberTicket, saveLocal, saveTab } from '../services/storage'
import { markSeen } from './useTicketNews'
import type { ChatRequest, ChatResult, ComplaintPublic, Language } from '../types/api'

export interface Entry {
  id: string
  role: 'user' | 'assistant'
  text: string
  /** Longer wording for the voice and the model, when a card shows the details. */
  spoken?: string
  result?: ChatResult
  /** Set on a student message that did not get through. */
  errorCode?: string
}

const HISTORY_TURNS = 10
// Long enough to keep a whole read-back: the server checks how the last reply ended.
const HISTORY_CHARS = 1000

const newId = () =>
  // randomUUID needs https; getRandomValues works everywhere.
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join('')

export function useChat(language: Language, onReply: (entry: Entry) => void) {
  // Kept on the device, so one phone counts as one person however often it returns.
  const [sessionId] = useState(() => loadLocal('messmate.session', newId()))
  const [entries, setEntries] = useState<Entry[]>(() => loadTab('messmate.entries', []))
  const [pending, setPending] = useState(false)
  const busy = useRef(false) // blocks a double tap before the next render

  // Layout effects run before the screen updates, so anything the student can see has
  // already been saved, even if they reload straight away.
  useLayoutEffect(() => saveLocal('messmate.session', sessionId), [sessionId])
  useLayoutEffect(() => saveTab('messmate.entries', entries), [entries])

  const addReply = useCallback(
    (reply: Omit<Entry, 'id' | 'role'>) => {
      const entry: Entry = { ...reply, id: newId(), role: 'assistant' }
      setEntries((all) => [...all, entry])
      onReply(entry)
    },
    [onReply],
  )

  /** A button spoke for the student, and the page answers without the server. */
  const addExchange = useCallback(
    (said: string, answer: string) => {
      setEntries((all) => [...all, { id: newId(), role: 'user', text: said }])
      addReply({ text: answer })
    },
    [addReply],
  )

  /** Send a message. Resolves to false if it did not get through. Passing a failed entry's id retries it under the same id, so the
   *  server can recognise a "yes" it has already acted on. */
  const send = useCallback(
    async (text: string, retryId?: string): Promise<boolean> => {
      if (busy.current) return true
      busy.current = true
      setPending(true)
      const id = retryId ?? newId()
      const earlier = entries.filter((e) => !e.errorCode && e.id !== id)
      setEntries([...entries.filter((e) => e.id !== id), { id, role: 'user', text }])

      const history: ChatRequest['history'] = earlier
        .slice(-HISTORY_TURNS)
        .map((e) => ({ role: e.role, content: (e.spoken ?? e.text).slice(0, HISTORY_CHARS) }))
      try {
        const response = await api.chat({
          session_id: sessionId,
          message: text,
          language,
          history,
          message_id: id,
        })
        const result = response.action
          ? ({ type: response.action.type, data: response.data } as ChatResult)
          : undefined
        if (result?.type === 'complaint_created') {
          const ticket = result.data as ComplaintPublic
          rememberTicket(ticket.ticket_code)
          markSeen(ticket)
        }
        addReply({ text: response.reply, result })
        return true
      } catch (error) {
        const errorCode = error instanceof ApiError ? error.code : 'server_error'
        setEntries((all) => all.map((e) => (e.id === id ? { ...e, errorCode } : e)))
        return false
      } finally {
        busy.current = false
        setPending(false)
      }
    },
    [entries, language, sessionId, addReply],
  )

  /** The server drops any unanswered draft when it next sees an empty history. */
  const clear = useCallback(() => setEntries([]), [])

  return { entries, pending, send, addReply, addExchange, clear }
}
