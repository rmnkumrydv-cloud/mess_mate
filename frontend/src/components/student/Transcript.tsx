import { useEffect, useRef, type ReactNode } from 'react'
import type { Entry } from '../../hooks/useChat'
import type { Progress } from '../../hooks/useSpeechSynthesis'
import { errorText, type Copy } from '../../services/copy'
import type { Language } from '../../types/api'
import { MenuCard } from '../shared/MenuCard'
import { SpokenText } from '../voice/SpokenText'
import { DraftCard } from './DraftCard'
import { TicketCard } from './TicketCard'

interface Props {
  entries: Entry[]
  pending: boolean
  /** Where the voice is in the newest reply, or null when it is quiet. */
  progress: Progress | null
  copy: Copy
  language: Language
  onSend: (text: string, retryId?: string) => void
  /** The words being spoken right now, shown after everything else. */
  children: ReactNode
  /** Changes when those words do, to keep them in view. */
  tail: string
}

export function Transcript(props: Props) {
  const { entries, pending, progress, copy, onSend } = props
  const list = useRef<HTMLDivElement>(null)
  const last = entries.at(-1)

  useEffect(() => {
    // The scrolling area runs bottom to top (column-reverse), so 0 is the newest line.
    // Keep the braces: newer Chrome returns a Promise from scroll methods, and React
    // would take anything returned here as a cleanup function and crash calling it.
    list.current?.closest('main')?.scrollTo({ top: 0 })
  }, [entries, pending, props.tail])

  return (
    <div ref={list} className="mt-auto flex flex-col gap-6 lg:my-auto">
      <div role="log" aria-live="polite" className="flex flex-col gap-6">
        {entries.map((entry) =>
          entry.role === 'user' ? (
            <div key={entry.id} className="ml-10 flex flex-col items-end">
              <p className="rounded-2xl rounded-br-sm bg-enamel-deep px-4 pt-2.5 pb-1.5 break-words">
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
            <div key={entry.id} className="mr-4 flex flex-col gap-4">
              <p
                className={`max-w-prose break-words text-balance ${
                  entry === last ? 'text-2xl leading-snug font-medium' : 'text-lg leading-snug'
                }`}
              >
                <SpokenText
                  text={entry.text}
                  progress={entry === last && !entry.spoken ? progress : null}
                />
              </p>
              <ResultCard {...props} entry={entry} isLast={entry === last} />
            </div>
          ),
        )}
      </div>
      {props.children}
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
}: { entry: Entry; isLast: boolean } & Omit<Props, 'entries' | 'children' | 'progress' | 'tail'>) {
  const result = entry.result
  switch (result?.type) {
    case 'menu_found':
      return <MenuCard menu={result.data} copy={copy} language={language} />
    case 'complaint_draft':
    case 'suggestion_draft':
    case 'praise_draft':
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
