import { useEffect, useMemo, useRef, useState } from 'react'
import { LoginForm } from '../components/admin/LoginForm'
import { SafetyAlerts } from '../components/admin/SafetyAlerts'
import { kitchenCopy } from '../components/kitchen/copy'
import { LanguageSwitch } from '../components/shared/LanguageSwitch'
import { foodFor, PLAIN_DAL } from '../components/thali/food'
import { Marigolds } from '../components/thali/Marigolds'
import type { BowlHandle, Phase } from '../components/voice/Bowl'
import { BowlButton } from '../components/voice/BowlButton'
import { Composer } from '../components/voice/Composer'
import { SpokenText } from '../components/voice/SpokenText'
import { useAdminToken } from '../hooks/useAdminToken'
import { useBriefing } from '../hooks/useBriefing'
import { useMicLevel } from '../hooks/useMicLevel'
import { adminApi } from '../services/api'
import { copyFor, errorText, formatDay } from '../services/copy'
import { loadLocal, saveLocal } from '../services/storage'
import type { Language } from '../types/api'

export function KitchenPage() {
  const [token, setToken] = useAdminToken()

  useEffect(() => {
    document.title = 'MessMate kitchen'
  }, [])

  if (!token) return <LoginForm title="MessMate kitchen" onLogin={setToken} />
  return <Kitchen token={token} onSignOut={() => setToken('')} />
}

const BIG_BUTTON =
  'min-h-14 flex-1 rounded-lg px-4 text-xl font-semibold leading-tight disabled:opacity-50'

function Kitchen({ token, onSignOut }: { token: string; onSignOut: () => void }) {
  const api = useMemo(() => adminApi(token), [token])
  const [language, setLanguage] = useState<Language>(() =>
    loadLocal<Language>('messmate.kitchen.language', 'hi-IN'),
  )
  const copy = useMemo(() => kitchenCopy(language), [language])
  const shared = copyFor(language)
  const bowl = useRef<BowlHandle>(null)
  const [typed, setTyped] = useState<string | null>(null)

  const talk = useBriefing(api, language, copy, {
    onWord: () => bowl.current?.word(),
    onSignedOut: onSignOut,
  })
  const { scene } = talk
  const level = useMicLevel(talk.listening, talk.words)

  useEffect(() => {
    document.documentElement.lang = language
    saveLocal('messmate.kitchen.language', language)
  }, [language])

  const phase: Phase = talk.listening
    ? 'listening'
    : talk.speaking
      ? 'speaking'
      : talk.thinking || scene.stage === 'loading'
        ? 'processing'
        : talk.errorCode
          ? 'error'
          : 'idle'

  const status = talk.errorCode
    ? errorText(shared, talk.errorCode)
    : phase === 'listening'
      ? copy.listening
      : phase === 'processing'
        ? copy.thinking
        : scene.stage !== 'issue'
          ? ''
          : phase === 'speaking'
            ? copy.speaking
            : talk.waiting
              ? copy.waiting
              : copy.listening

  const issue = scene.stage === 'issue' ? scene.issue : undefined
  const praise = scene.stage === 'praise' ? scene.briefing?.praise : undefined
  const dish = issue?.dish ?? praise?.dishes[0]
  const food = dish && foodFor(dish).liquid ? foodFor(dish) : PLAIN_DAL
  const idle = scene.stage === 'ready' || scene.stage === 'finished'

  return (
    <div className="on-enamel isolate flex h-dvh flex-col overflow-hidden bg-enamel text-white" data-phase={phase}>
      {praise && <Marigolds />}
      <header className="mx-auto flex w-full max-w-3xl shrink-0 items-center justify-between gap-3 px-4 py-3">
        <h1 className="text-2xl font-extrabold">{copy.title}</h1>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onSignOut}
            className="min-h-11 rounded-md px-2 hover:bg-enamel-deep"
          >
            {copy.signOut}
          </button>
          <LanguageSwitch
            label={copy.language}
            language={language}
            onChange={(next) => {
              talk.reset()
              setLanguage(next)
            }}
          />
        </div>
      </header>

      <div className="painted-band shrink-0" />
      <main className="mx-auto flex min-h-0 w-full max-w-3xl flex-1 flex-col gap-4 overflow-y-auto px-4 pt-4 pb-4">
        {scene.briefing && (
          <SafetyAlerts
            alerts={scene.briefing.alerts}
            language={language}
            short={scene.stage === 'issue'}
          />
        )}

        {praise ? (
          <article className="my-auto">
            <h2 className="text-[clamp(4rem,20vw,7rem)] leading-none font-extrabold text-haldi">
              {copy.shabash}
            </h2>
            <p className="mt-2 text-3xl leading-tight font-bold text-balance">
              {copy.liked(praise.people)}
            </p>
            <p className="mt-5 text-2xl leading-snug font-medium text-balance">
              <SpokenText text={scene.line} progress={talk.progress} />
            </p>
          </article>
        ) : issue ? (
          <article className="my-auto">
            <p className="text-lg text-enamel-soft">
              {copy.position(scene.position!, scene.total!)}
              {issue.is_demo && ` (${copy.demo})`}
            </p>
            <div className="mt-1 flex items-end gap-4">
              <p className="shrink-0 text-center">
                <span className="block text-[clamp(4rem,12dvh,6.5rem)] leading-[0.8] font-bold text-haldi">
                  {issue.people}
                </span>
                <span className="text-lg">{copy.people(issue.people)}</span>
              </p>
              <div className="pb-1">
                <h2 className="text-4xl leading-tight font-bold text-balance">
                  {issue.dish ?? shared.categories[issue.category]}
                </h2>
                <p className="text-lg text-enamel-soft">
                  {[issue.meal_type && shared.meals[issue.meal_type], formatDay(issue.incident_date, language)]
                    .filter(Boolean)
                    .join(', ')}
                </p>
              </div>
            </div>
            {scene.answer ? (
              <div className="coupon-edge mt-6 bg-coupon px-5 pt-5 pb-4 text-ink">
                <p>{copy.yourAnswer}</p>
                <p className="text-2xl leading-snug font-semibold break-words">{scene.answer}</p>
              </div>
            ) : (
              <p className="mt-6 text-2xl leading-snug font-medium text-balance">
                <SpokenText text={scene.line} progress={talk.progress} />
              </p>
            )}
            {talk.words && (
              <p
                data-testid="live-words"
                className="mt-5 text-3xl leading-tight font-semibold break-words text-haldi"
              >
                {talk.words}
              </p>
            )}
          </article>
        ) : (
          <div className="my-auto">
            <h2 className="text-[clamp(1.9rem,8vw,3rem)] leading-[1.12] font-bold text-balance">
              {scene.line ? <SpokenText text={scene.line} progress={talk.progress} /> : copy.invite}
            </h2>
            {scene.stage === 'ready' && <p className="mt-4 text-lg leading-snug">{copy.inviteHelp}</p>}
          </div>
        )}
      </main>

      <section className="shrink-0 px-4 pt-2 pb-[max(1rem,env(safe-area-inset-bottom))]">
        <div className="mx-auto flex max-w-3xl flex-col items-center gap-3">
          <BowlButton
            ref={bowl}
            phase={phase}
            level={level}
            food={food}
            label={idle ? (scene.stage === 'ready' ? copy.start : copy.again) : talk.listening ? copy.finish : copy.press}
            disabled={phase === 'processing' || scene.stage === 'opening' || !!praise}
            countdownMs={null}
            onPress={idle ? talk.start : talk.tap}
            className={issue || praise ? 'size-[min(8rem,17dvh)]' : 'size-[min(16rem,38dvh)]'}
          />
          <p
            role={talk.errorCode ? 'alert' : 'status'}
            className={`mt-2 min-h-7 text-center text-lg leading-tight ${
              talk.errorCode ? 'rounded-md bg-mirchi-pale px-3 py-1 text-mirchi' : ''
            }`}
          >
            {idle && !talk.errorCode ? (scene.stage === 'ready' ? copy.start : copy.again) : status}
          </p>

          {issue && typed !== null && !scene.answer && (
            <div className="flex w-full">
              <Composer
                text={typed}
                label={copy.inputLabel}
                placeholder={copy.inputLabel}
                sendLabel={copy.send}
                disabled={phase === 'processing'}
                onChange={setTyped}
                onSend={() => {
                  talk.hear(typed.trim())
                  setTyped(null)
                }}
              />
            </div>
          )}

          {issue && scene.answer && (
            <div className="flex w-full gap-3">
              <button
                type="button"
                onClick={() => talk.press('yes')}
                className={`${BIG_BUTTON} bg-haldi text-ink hover:bg-haldi-deep`}
              >
                {copy.send}
              </button>
              <button
                type="button"
                onClick={() => talk.press('no')}
                className={`${BIG_BUTTON} border border-enamel-soft hover:bg-enamel-deep`}
              >
                {copy.redo}
              </button>
            </div>
          )}
          {talk.running && (
            <div className="flex w-full gap-3">
              {praise && (
                <button type="button" onClick={() => talk.press('skip')} className={`${BIG_BUTTON} bg-enamel-deep`}>
                  {copy.next}
                </button>
              )}
              {issue && (
                <>
                  <button type="button" onClick={() => talk.press('skip')} className={`${BIG_BUTTON} bg-enamel-deep`}>
                    {copy.next}
                  </button>
                  <button type="button" onClick={() => talk.press('repeat')} className={`${BIG_BUTTON} bg-enamel-deep`}>
                    {copy.repeat}
                  </button>
                </>
              )}
              <button type="button" onClick={() => talk.press('stop')} className={`${BIG_BUTTON} bg-enamel-deep`}>
                {copy.stop}
              </button>
            </div>
          )}
          {issue && typed === null && !scene.answer && (
            <button
              type="button"
              onClick={() => setTyped('')}
              className="min-h-11 underline underline-offset-4"
            >
              {copy.type}
            </button>
          )}
        </div>
      </section>
    </div>
  )
}
