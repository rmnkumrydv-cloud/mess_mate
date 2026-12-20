import type { Ref } from 'react'
import { errorText, type Copy } from '../../services/copy'
import { CloseIcon, KeyboardIcon, TurnsIcon } from '../shared/icons'
import type { Food } from '../thali/food'
import { Thali } from '../thali/Thali'
import type { BowlHandle, Phase } from '../voice/Bowl'
import { BowlButton } from '../voice/BowlButton'
import { Composer } from '../voice/Composer'
import { SideButton } from '../voice/SideButton'

interface Props {
  bowl: Ref<BowlHandle>
  level: () => number
  phase: Phase
  errorCode: string | null
  talking: boolean
  food: Food
  /** The dishes to lay out before the first message. Empty when no menu is saved. */
  plate: string[] | null
  onDish: (dish: string) => void
  countdownMs: number | null
  handsFree: boolean
  typing: boolean
  text: string
  copy: Copy
  onBowl: () => void
  onEnd: () => void
  onHandsFree: () => void
  onTyping: (open: boolean) => void
  onText: (text: string) => void
  onSend: () => void
  quickActions: { label: string; onClick: () => void }[]
}

/** The bowl and everything around it. On a wide screen it fills the left side. */
export function VoiceDock(props: Props) {
  const { phase, errorCode, copy, typing, talking } = props
  const busy = phase === 'processing'
  const quiet = !talking && (phase === 'idle' || phase === 'error')

  const status =
    phase === 'error' && errorCode
      ? errorText(copy, errorCode)
      : phase === 'idle' || phase === 'error'
        ? typing && props.text.trim()
          ? copy.review
          : copy.idle
        : phase === 'speaking' && !talking
          ? copy.speakingOnce
          : copy[phase]

  const size = typing
    ? 'size-20'
    : props.plate?.length
      ? 'size-[38%]'
      : props.plate
        ? 'size-[min(14rem,58vw,32dvh)] lg:size-[min(26rem,52dvh)]'
        : 'size-[min(9rem,38vw,22dvh)] lg:size-[min(26rem,52dvh)]'

  const bowl = (
    <BowlButton
      ref={props.bowl}
      phase={phase}
      level={props.level}
      food={props.food}
      label={phase === 'listening' ? copy.micStop : copy.micStart}
      disabled={busy}
      countdownMs={props.countdownMs}
      onPress={props.onBowl}
      className={size}
    />
  )

  return (
    <section
      data-phase={phase}
      data-talking={talking}
      aria-label={copy.talkArea}
      className="shrink-0 px-4 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))] lg:flex lg:flex-col lg:justify-center lg:px-10"
    >
      {typing ? (
        <div className="mx-auto flex w-full max-w-2xl items-center gap-3 lg:my-6">
          {bowl}
          <Composer
            text={props.text}
            label={copy.inputLabel}
            placeholder={copy.inputPlaceholder}
            sendLabel={copy.send}
            disabled={busy || phase === 'listening'}
            onChange={props.onText}
            onSend={props.onSend}
          />
        </div>
      ) : (
        // On a phone the two controls sit in the corners the round bowl leaves free.
        <div className="relative mx-auto flex w-full max-w-sm justify-center pb-2 lg:flex-col lg:items-center lg:gap-6 lg:pb-2">
          {props.plate?.length ? (
            <Thali items={props.plate} labelFor={copy.talkAbout} onDish={props.onDish}>
              {bowl}
            </Thali>
          ) : (
            bowl
          )}
          <div
            className={`pointer-events-none absolute inset-x-0 flex ${props.plate?.length ? '-bottom-10' : '-bottom-4'} justify-between *:pointer-events-auto lg:static lg:justify-center lg:gap-8`}
          >
            <TypeButton {...props} />
            <TurnButton {...props} />
          </div>
        </div>
      )}

      <div
        className={`mx-auto mt-2 flex min-h-11 max-w-xl items-center justify-center gap-4 text-center ${
          typing ? '' : 'px-18 sm:px-0'
        }`}
      >
        <p
          role={phase === 'error' ? 'alert' : 'status'}
          className={
            phase === 'error'
              ? 'rounded-md bg-mirchi-pale px-3 py-1 text-mirchi'
              : 'text-lg leading-tight'
          }
        >
          {status}
        </p>
        {typing && (
          <button
            type="button"
            onClick={() => props.onTyping(false)}
            className="min-h-11 shrink-0 underline underline-offset-4"
          >
            {copy.hideTyping}
          </button>
        )}
      </div>

      <div className={`mx-auto mt-2 grid w-full max-w-xl grid-cols-4 gap-2 max-[370px]:grid-cols-2 ${quiet ? '' : 'invisible'}`}>
        {props.quickActions.map((action) => (
          <button
            key={action.label}
            type="button"
            onClick={action.onClick}
            className="min-h-13 rounded-md border max-[370px]:min-h-11 border-enamel-soft px-1 text-sm leading-tight text-balance hover:bg-enamel-deep sm:text-base"
          >
            {action.label}
          </button>
        ))}
      </div>
    </section>
  )
}

function TypeButton({ copy, phase, onTyping }: Props) {
  return (
    <SideButton label={copy.type} disabled={phase === 'processing'} onPress={() => onTyping(true)}>
      <KeyboardIcon />
    </SideButton>
  )
}

function TurnButton({ copy, phase, talking, handsFree, onEnd, onHandsFree }: Props) {
  if (talking || phase === 'speaking')
    return (
      <SideButton label={talking ? copy.endTalk : copy.stopSpeaking} onPress={onEnd}>
        <CloseIcon />
      </SideButton>
    )
  return (
    <SideButton
      label={handsFree ? copy.handsFreeOn : copy.handsFreeOff}
      pressed={handsFree}
      onPress={onHandsFree}
    >
      <TurnsIcon />
    </SideButton>
  )
}
