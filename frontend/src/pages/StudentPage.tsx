import { useCallback, useEffect, useRef, useState } from 'react'
import { Header } from '../components/student/Header'
import { TrackDialog } from '../components/student/TrackDialog'
import { Transcript } from '../components/student/Transcript'
import { VoiceDock } from '../components/student/VoiceDock'
import { Welcome } from '../components/student/Welcome'
import { foodFor, mainDish, PLAIN_DAL } from '../components/thali/food'
import { Marigolds } from '../components/thali/Marigolds'
import type { BowlHandle, Phase } from '../components/voice/Bowl'
import { LiveWords } from '../components/voice/LiveWords'
import { useChat, type Entry } from '../hooks/useChat'
import { useLatest } from '../hooks/useLatest'
import { useMicLevel } from '../hooks/useMicLevel'
import { useTalk } from '../hooks/useTalk'
import { useTodaysMeal } from '../hooks/useTodaysMeal'
import { markSeen, useTicketNews } from '../hooks/useTicketNews'
import { api, ApiError } from '../services/api'
import { copyFor, errorText } from '../services/copy'
import { loadLocal, saveLocal } from '../services/storage'
import type { ComplaintPublic, Language } from '../types/api'

const browserLanguage = (): Language =>
  navigator.languages.some((code) => code.startsWith('hi')) ? 'hi-IN' : 'en-IN'

// Worth saying once on a device without the voice, not after every reply.
const SAY_ONCE = ['voice-missing', 'voice-unsupported']

export function StudentPage() {
  const [language, setLanguage] = useState<Language>(() =>
    loadLocal<Language>('messmate.language', browserLanguage()),
  )
  const [soundOn, setSoundOn] = useState(() => loadLocal('messmate.sound', true))
  const [handsFree, setHandsFree] = useState(() => loadLocal('messmate.handsfree', true))
  const [typing, setTyping] = useState(false)
  const [text, setText] = useState('')
  const [errorCode, setErrorCode] = useState<string | null>(null)
  const [setupError, setSetupError] = useState<string | null>(null)
  const [loadingMenu, setLoadingMenu] = useState(false)
  const [tracking, setTracking] = useState(false)
  const [thanks, setThanks] = useState(0) // how many times flowers have been earned
  const [chosenDish, setChosenDish] = useState<string | null>(null)
  const copy = copyFor(language)

  const bowl = useRef<BowlHandle>(null)
  const warned = useRef(new Set<string>())
  const onError = useCallback((code: string) => {
    if (SAY_ONCE.includes(code) && warned.current.has(code)) return
    warned.current.add(code)
    setErrorCode(code)
    if (code === 'mic-unsupported' || code === 'mic-insecure') setTyping(true)
  }, [])

  const talk = useTalk({
    language,
    soundOn,
    handsFree,
    onSay: (words) => send(words),
    onReview: (words) => {
      setText(words)
      setTyping(true)
    },
    onError,
    onWord: () => bowl.current?.word(),
  })
  const talkNow = useLatest(talk)
  const onReply = useCallback(
    (entry: Entry) => {
      if (entry.result?.type === 'praise_created') setThanks((n) => n + 1)
      talkNow.current.reply(entry.spoken ?? entry.text)
    },
    [talkNow],
  )
  const chat = useChat(language, onReply)
  const level = useMicLevel(talk.listening, talk.words)
  const meal = useTodaysMeal()
  const items = meal?.items ?? []
  // A dish with no surface, like roti, can be talked about but not poured in the bowl.
  const inBowl = chosenDish && foodFor(chosenDish).liquid ? chosenDish : mainDish(items)
  const food = inBowl ? foodFor(inBowl) : PLAIN_DAL

  useEffect(() => {
    document.documentElement.lang = language
    saveLocal('messmate.language', language)
  }, [language])
  useEffect(() => saveLocal('messmate.sound', soundOn), [soundOn])
  useEffect(() => saveLocal('messmate.handsfree', handsFree), [handsFree])

  useEffect(() => {
    api.health().then(
      (health) => setSetupError(health.llm_configured ? null : 'llm_not_configured'),
      (error: ApiError) => setSetupError(error.code),
    )
  }, [])

  const phase: Phase = talk.listening
    ? 'listening'
    : talk.countdownMs !== null
      ? 'sending'
      : chat.pending || loadingMenu
        ? 'processing'
        : talk.speaking
          ? 'speaking'
          : errorCode
            ? 'error'
            : 'idle'

  useTicketNews(phase === 'idle' && !talk.talking && !typing, (ticket) => {
    const about = ticket.dish ?? copy.categories[ticket.category]
    chat.addReply({
      text: copy.news(about, ticket.admin_note, copy.statuses[ticket.status]),
      result: { type: 'complaint_status', data: ticket },
    })
  })

  function send(message: string, retryId?: string) {
    setErrorCode(null)
    setText('')
    setTyping(false)
    talk.quiet()
    // After a failure, leave the choice to try again to the student.
    void chat.send(message, retryId).then((ok) => ok || talkNow.current.end())
  }

  function pressBowl() {
    if (talk.listening) return talk.finish()
    setErrorCode(null)
    setTyping(false)
    setText('')
    talk.start()
  }

  function fixWords() {
    setText(talk.hold())
    setTyping(true)
  }

  function openTyping(open: boolean) {
    if (open) talk.end()
    setErrorCode(null)
    setTyping(open)
  }

  /** A button asks the question, then the student answers it out loud. */
  function ask(question: string) {
    setErrorCode(null)
    talk.begin()
    chat.addReply({ text: question })
  }

  /** A dish on the plate was pressed. */
  function talkAbout(dish: string) {
    if (!meal) return
    setErrorCode(null)
    setChosenDish(dish)
    talk.begin()
    chat.addExchange(copy.aboutDish(dish, copy.meals[meal.meal_type]), copy.howWasIt)
  }

  async function showMenu() {
    setErrorCode(null)
    talk.end()
    setLoadingMenu(true)
    try {
      const menu = await api.menuToday()
      const spoken = menu.meals
        .map((meal) => `${copy.meals[meal.meal_type]}: ${meal.items.join(', ')}.`)
        .join(' ')
      chat.addReply(
        menu.available
          ? { text: copy.quickMenu, spoken, result: { type: 'menu_found', data: menu } }
          : { text: copy.menuMissing },
      )
    } catch (error) {
      setErrorCode(error instanceof ApiError ? error.code : 'server_error')
    } finally {
      setLoadingMenu(false)
    }
  }

  function showTicket(ticket: ComplaintPublic) {
    setTracking(false)
    setErrorCode(null)
    markSeen(ticket)
    chat.addReply({
      text: `${ticket.ticket_code}: ${copy.statuses[ticket.status]}`,
      result: { type: 'complaint_status', data: ticket },
    })
  }

  const showWords = phase === 'listening' || phase === 'sending'
  const isStart = chat.entries.length === 0 && !showWords

  return (
    <div className="on-enamel isolate flex h-dvh flex-col overflow-hidden bg-enamel text-white">
      {thanks > 0 && <Marigolds key={thanks} />}
      <Header
        copy={copy}
        language={language}
        soundOn={soundOn}
        canClear={chat.entries.length > 0 && !chat.pending}
        onLanguage={(next) => {
          talk.end()
          setErrorCode(null)
          setLanguage(next)
        }}
        onSound={() => {
          if (soundOn) talk.end()
          setSoundOn(!soundOn)
        }}
        onClear={() => {
          talk.end()
          setErrorCode(null)
          chat.clear()
          setChosenDish(null)
        }}
      />

      <div className="painted-band shrink-0" />
      <div className="flex min-h-0 flex-1 flex-col lg:grid lg:grid-cols-2 lg:grid-rows-1">
        {/* Only the conversation scrolls. column-reverse holds it to the bottom edge, so the
            newest card stays in view even when the area below it grows or shrinks. */}
        <main className="fade-top flex min-h-0 flex-1 flex-col-reverse overflow-y-auto lg:order-2">
          <div className="mx-auto flex min-h-full w-full max-w-2xl shrink-0 flex-col px-4 pt-5 pb-4 lg:pr-10 lg:pb-10">
            {setupError && (
              <p role="alert" className="mb-4 rounded-md bg-mirchi-pale px-4 py-2 text-mirchi">
                {errorText(copy, setupError)}
              </p>
            )}
            {isStart ? (
              <Welcome meal={meal} copy={copy} />
            ) : (
              <Transcript
                entries={chat.entries}
                pending={chat.pending}
                progress={talk.progress}
                copy={copy}
                language={language}
                onSend={send}
                tail={showWords ? talk.words || 'listening' : ''}
              >
                {showWords && (
                  <LiveWords
                    words={talk.words}
                    placeholder={copy.heardNothingYet}
                    onFix={phase === 'sending' ? fixWords : undefined}
                    fixLabel={copy.fix}
                  />
                )}
              </Transcript>
            )}
          </div>
        </main>

        <VoiceDock
          bowl={bowl}
          level={level}
          phase={phase}
          errorCode={errorCode}
          talking={talk.talking}
          food={food}
          plate={chat.entries.length === 0 ? items : null}
          onDish={talkAbout}
          countdownMs={talk.countdownMs}
          handsFree={handsFree}
          typing={typing}
          text={text}
          copy={copy}
          onBowl={pressBowl}
          onEnd={talk.end}
          onHandsFree={() => setHandsFree(!handsFree)}
          onTyping={openTyping}
          onText={(next) => {
            setText(next)
            setErrorCode(null)
          }}
          onSend={() => send(text.trim())}
          quickActions={[
            { label: copy.quickMenu, onClick: showMenu },
            { label: copy.quickReport, onClick: () => ask(copy.askProblem) },
            { label: copy.quickTrack, onClick: () => setTracking(true) },
            { label: copy.quickSuggest, onClick: () => ask(copy.askSuggestion) },
          ]}
        />
      </div>

      {tracking && (
        <TrackDialog copy={copy} onFound={showTicket} onClose={() => setTracking(false)} />
      )}
    </div>
  )
}
