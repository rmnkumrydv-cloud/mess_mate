import { useEffect, useRef, type FormEvent, type KeyboardEvent } from 'react'
import { SendIcon } from '../shared/icons'

interface Props {
  text: string
  label: string
  placeholder: string
  sendLabel: string
  disabled: boolean
  onChange: (text: string) => void
  onSend: () => void
}

/** Typing: the fallback when speaking is not possible, and the place to fix a word. */
export function Composer(props: Props) {
  const box = useRef<HTMLTextAreaElement>(null)
  const ready = props.text.trim() !== '' && !props.disabled

  useEffect(() => box.current?.focus(), [])

  function submit(event?: FormEvent) {
    event?.preventDefault()
    if (ready) props.onSend()
  }

  function onKeyDown(event: KeyboardEvent) {
    // isComposing: Enter may be choosing a Hindi word in the keyboard's suggestions.
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      submit()
    }
  }

  return (
    <form onSubmit={submit} className="relative min-w-0 flex-1">
      <textarea
        ref={box}
        value={props.text}
        onChange={(event) => props.onChange(event.target.value)}
        onKeyDown={onKeyDown}
        rows={2}
        maxLength={1000}
        aria-label={props.label}
        placeholder={props.placeholder}
        className="block h-20 w-full resize-none rounded-lg bg-white py-2 pr-16 pl-3 text-left leading-snug text-ink placeholder:text-ink-soft"
      />
      <button
        type="submit"
        disabled={!ready}
        aria-label={props.sendLabel}
        className="absolute right-2 bottom-2 grid size-12 place-items-center rounded-md bg-haldi pt-0 text-ink hover:bg-haldi-deep focus-visible:outline-ink! disabled:bg-wall disabled:text-ink-soft"
      >
        <SendIcon />
      </button>
    </form>
  )
}
