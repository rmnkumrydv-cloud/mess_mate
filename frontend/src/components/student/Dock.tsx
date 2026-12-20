import type { FormEvent, KeyboardEvent } from 'react'
import { errorText, type Copy } from '../../services/copy'
import { MicIcon, SendIcon, StopIcon } from '../shared/icons'

export type Phase = 'idle' | 'listening' | 'processing' | 'speaking' | 'error'

interface Props {
  phase: Phase
  errorCode: string | null
  text: string
  copy: Copy
  onTextChange: (text: string) => void
  onMic: () => void
  onStopSpeaking: () => void
  onSend: () => void
  quickActions: { label: string; onClick: () => void }[]
}

/** The painted lower wall: everything the student presses lives here. */
export function Dock(props: Props) {
  const { phase, errorCode, text, copy } = props
  const hasText = text.trim() !== ''
  const busy = phase === 'processing'
  const listening = phase === 'listening'

  const status =
    phase === 'error' && errorCode
      ? errorText(copy, errorCode)
      : phase === 'idle' || phase === 'error'
        ? hasText
          ? copy.review
          : copy.idle
        : copy[phase]

  function submit(event?: FormEvent) {
    event?.preventDefault()
    if (hasText && !busy && !listening) props.onSend()
  }

  function onKeyDown(event: KeyboardEvent) {
    // isComposing: Enter may be choosing a Hindi word in the keyboard's suggestions.
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      submit()
    }
  }

  return (
    <div
      data-phase={phase}
      className="on-enamel shrink-0 border-t-[6px] border-enamel-deep bg-enamel text-white"
    >
      <div className="mx-auto max-w-2xl px-4 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))]">
        <div className="grid grid-cols-4 gap-2 pb-3">
          {props.quickActions.map((action) => (
            <button
              key={action.label}
              type="button"
              disabled={busy || listening}
              onClick={action.onClick}
              className="min-h-13 rounded-md border border-white/50 px-1 text-sm leading-tight text-balance sm:text-base hover:bg-enamel-deep disabled:opacity-50"
            >
              {action.label}
            </button>
          ))}
        </div>

        <form onSubmit={submit} className="flex items-end gap-3">
          <button
            type="button"
            onClick={props.onMic}
            disabled={busy}
            aria-label={listening ? copy.micStop : copy.micStart}
            aria-pressed={listening}
            className={`grid size-[4.5rem] shrink-0 place-items-center rounded-full pt-0 disabled:opacity-50 ${
              listening
                ? 'mic-live bg-white text-mirchi'
                : hasText
                  ? 'bg-enamel-deep text-white'
                  : 'bg-haldi text-ink hover:bg-haldi-deep'
            }`}
          >
            {listening ? <StopIcon className="size-9" /> : <MicIcon className="size-9" />}
          </button>

          <div className="relative min-w-0 flex-1">
            <textarea
              value={text}
              onChange={(event) => props.onTextChange(event.target.value)}
              onKeyDown={onKeyDown}
              readOnly={listening}
              rows={2}
              maxLength={1000}
              aria-label={copy.inputLabel}
              placeholder={copy.inputPlaceholder}
              className="block h-[4.5rem] w-full resize-none rounded-lg bg-white py-2 pr-16 pl-3 leading-snug text-ink placeholder:text-ink-soft"
            />
            <button
              type="submit"
              disabled={!hasText || busy || listening}
              aria-label={copy.send}
              className="absolute right-2 bottom-2 grid size-12 place-items-center rounded-md bg-haldi pt-0 text-ink hover:bg-haldi-deep focus-visible:outline-ink! disabled:bg-wall disabled:text-ink-soft"
            >
              <SendIcon />
            </button>
          </div>
        </form>

        <div className="mt-2 flex min-h-11 items-center justify-between gap-3">
          <p
            role={phase === 'error' ? 'alert' : 'status'}
            className={phase === 'error' ? 'rounded-md bg-mirchi-pale px-3 py-1 text-mirchi' : ''}
          >
            {status}
          </p>
          {phase === 'speaking' && (
            <button
              type="button"
              onClick={props.onStopSpeaking}
              className="min-h-11 shrink-0 font-semibold underline underline-offset-4"
            >
              {copy.stopSpeaking}
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
