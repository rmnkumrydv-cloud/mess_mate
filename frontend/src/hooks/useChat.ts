import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import { api, ApiError } from '../services/api'
import { loadTab, rememberTicket, saveTab } from '../services/storage'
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
const HISTORY_CHARS = 600

const newId = () =>
  // randomUUID needs https; getRandomValues works everywhere.
  Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, '0')).join('')

export function useChat(language: Language, onReply: (entry: Entry) => void) {
  const [sessionId, setSessionId] = useState(() => loadTab('messmate.session', newId()))
  const [entries, setEntries] = useState<Entry[]>(() => loadTab('messmate.entries', []))
  const [pending, setPending] = useState(false)
  const busy = useRef(false) // blocks a double tap before the next render

  // Layout effects run before the screen updates, so anything the student can see has
  // already been saved, even if they reload straight away.
  useLayoutEffect(() => saveTab('messmate.session', sessionId), [sessionId])
  useLayoutEffect(() => saveTab('messmate.entries', entries), [entries])

  const addReply = useCallback(
    (reply: Omit<Entry, 'id' | 'role'>) => {
      const entry: Entry = { ...reply, id: newId(), role: 'assistant' }
      setEntries((all) => [...all, entry])
      onReply(entry)
    },
    [onReply],
  )

  /** Send a message. Passing a failed entry's id retries it under the same id, so the
   *  server can recognise a "yes" it has already acted on. */
  const send = useCallback(
    async (text: string, retryId?: string) => {
      if (busy.current) return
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
          rememberTicket((result.data as ComplaintPublic).ticket_code)
        }
        addReply({ text: response.reply, result })
      } catch (error) {
        const errorCode = error instanceof ApiError ? error.code : 'server_error'
        setEntries((all) => all.map((e) => (e.id === id ? { ...e, errorCode } : e)))
      } finally {
        busy.current = false
        setPending(false)
      }
    },
    [entries, language, sessionId, addReply],
  )

  const clear = useCallback(() => {
    setEntries([])
    setSessionId(newId())
  }, [])

  return { entries, pending, send, addReply, clear }
}
