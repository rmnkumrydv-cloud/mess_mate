import type { Ref } from 'react'
import { MicIcon, StopIcon } from '../shared/icons'
import type { Food } from '../thali/food'
import { Bowl, type BowlHandle, type Phase } from './Bowl'

interface Props {
  ref?: Ref<BowlHandle>
  phase: Phase
  level: () => number
  food?: Food
  label: string
  disabled?: boolean
  /** Length of the pause before sending, shown as a ring that empties. */
  countdownMs: number | null
  onPress: () => void
  className: string
}

/** The bowl as the one big control: press to talk, press again when finished. */
export function BowlButton(props: Props) {
  const listening = props.phase === 'listening'
  return (
    <button
      type="button"
      onClick={props.onPress}
      disabled={props.disabled}
      aria-label={props.label}
      aria-pressed={listening}
      className={`group relative shrink-0 rounded-full pt-0 outline-offset-8 transition-[width,height] duration-300 ${props.className}`}
    >
      <Bowl ref={props.ref} phase={props.phase} level={props.level} food={props.food} className="size-full" />
      {props.countdownMs !== null && (
        <svg viewBox="0 0 100 100" className="absolute -inset-[5%] size-[110%] -rotate-90" aria-hidden="true">
          <circle
            cx="50"
            cy="50"
            r="48.5"
            pathLength="1"
            className="countdown fill-none stroke-white"
            strokeWidth="2.5"
            style={{ animationDuration: `${props.countdownMs}ms` }}
          />
        </svg>
      )}
      <span
        className={`absolute bottom-[-4%] left-1/2 grid size-[27%] min-h-9 min-w-9 -translate-x-1/2 place-items-center rounded-full border-4 border-enamel ${
          listening ? 'bg-mirchi text-white' : 'bg-white text-ink group-hover:bg-wall'
        } ${props.disabled ? 'opacity-0' : ''}`}
      >
        {listening ? <StopIcon className="size-3/5" /> : <MicIcon className="size-3/5" />}
      </span>
    </button>
  )
}
