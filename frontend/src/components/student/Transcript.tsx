import { useEffect, useRef } from 'react'
import type { Entry } from '../../hooks/useChat'
import { errorText, type Copy } from '../../services/copy'
import type { Language } from '../../types/api'
import { MenuCard } from '../shared/MenuCard'
import { DraftCard } from './DraftCard'
import { TicketCard } from './TicketCard'

interface Props {
  entries: Entry[]
  pending: boolean
  copy: Copy
  language: Language
  onSend: (text: string, retryId?: string) => void
}

export function Transcript({ entries, pending, copy, language, onSend }: Props) {
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => {
    // Keep the braces. Newer Chrome returns a Promise from scrollIntoView, and React
    // would take anything returned here as a cleanup function and crash calling it.
    end.current?.scrollIntoView({ block: 'end' })
  }, [entries, pending])

  return (
    <div role="log" aria-live="polite" className="flex flex-col gap-5">
      {entries.map((entry, index) =>
        entry.role === 'user' ? (
          <div key={entry.id} className="ml-10 flex flex-col items-end">
            <p className="rounded-2xl rounded-br-sm bg-enamel px-4 pt-2.5 pb-1.5 break-words text-white">
              <span className="sr-only">{copy.you}: </span>
              {entry.text}
            </p>
            {entry.errorCode && (
              <div role="alert" className="mt-2 rounded-md bg-mirchi-pale px-4 py-2 text-mirchi">
                <p>{errorText(copy, entry.errorCode)}</p>
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => onSend(entry.text, entry.id)}
                  className="min-h-11 font-semibold underline underline-offset-4 disabled:opacity-60"
                >
                  {copy.retry}
                </button>
              </div>
            )}
          </div>
        ) : (
          <div key={entry.id} className="mr-6 flex flex-col gap-3">
            <p className="max-w-prose text-lg leading-snug break-words">{entry.text}</p>
            <ResultCard
              entry={entry}
              isLast={index === entries.length - 1}
              {...{ pending, copy, language, onSend }}
            />
          </div>
        ),
      )}
      {pending && <p className="text-lg text-ink-soft">{copy.processing}</p>}
      <div ref={end} />
    </div>
  )
}

function ResultCard({
  entry,
  isLast,
  pending,
  copy,
  language,
  onSend,
}: { entry: Entry; isLast: boolean } & Omit<Props, 'entries'>) {
  const result = entry.result
  switch (result?.type) {
    case 'menu_found':
      return <MenuCard menu={result.data} copy={copy} language={language} />
    case 'complaint_draft':
    case 'suggestion_draft':
      return (
        <DraftCard
          draft={result.data}
          active={isLast}
          disabled={pending}
          onAnswer={onSend}
          {...{ copy, language }}
        />
      )
    case 'complaint_created':
    case 'complaint_status':
      return (
        <TicketCard
          ticket={result.data}
          isNew={result.type === 'complaint_created'}
          copy={copy}
          language={language}
        />
      )
    default:
      return null
  }
}
