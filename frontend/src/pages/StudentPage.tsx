import { useCallback, useEffect, useRef, useState } from 'react'
import { Dock, type Phase } from '../components/student/Dock'
import { Header } from '../components/student/Header'
import { TrackDialog } from '../components/student/TrackDialog'
import { Transcript } from '../components/student/Transcript'
import { useChat, type Entry } from '../hooks/useChat'
import { useSpeechRecognition } from '../hooks/useSpeechRecognition'
import { useSpeechSynthesis } from '../hooks/useSpeechSynthesis'
import { api, ApiError } from '../services/api'
import { copyFor, errorText } from '../services/copy'
import { loadLocal, saveLocal } from '../services/storage'
import type { ComplaintPublic, Language } from '../types/api'

const browserLanguage = (): Language =>
  navigator.languages.some((code) => code.startsWith('hi')) ? 'hi-IN' : 'en-IN'

export function StudentPage() {
  const [language, setLanguage] = useState<Language>(() =>
    loadLocal<Language>('messmate.language', browserLanguage()),
  )
  const [soundOn, setSoundOn] = useState(() => loadLocal('messmate.sound', true))
  const [text, setText] = useState('')
  const [errorCode, setErrorCode] = useState<string | null>(null)
  const [setupError, setSetupError] = useState<string | null>(null)
  const [loadingMenu, setLoadingMenu] = useState(false)
  const [tracking, setTracking] = useState(false)
  const copy = copyFor(language)

  // "No voice on this device" is worth saying once, not after every reply.
  const warned = useRef(new Set<string>())
  const onVoiceError = useCallback((code: string) => {
    if (code !== 'voice-failed' && warned.current.has(code)) return
    warned.current.add(code)
    setErrorCode(code)
  }, [])
  const voice = useSpeechSynthesis(onVoiceError)
  const { speak, stop: stopVoice } = voice

  const sound = useRef(soundOn)
  const onReply = useCallback(
    (entry: Entry) => {
      if (sound.current) speak(entry.spoken ?? entry.text)
    },
    [speak],
  )
  const chat = useChat(language, onReply)
  const mic = useSpeechRecognition(language, setText, setErrorCode)

  useEffect(() => {
    document.documentElement.lang = language
    saveLocal('messmate.language', language)
  }, [language])

  useEffect(() => {
    sound.current = soundOn
    saveLocal('messmate.sound', soundOn)
  }, [soundOn])

  useEffect(() => {
    api.health().then(
      (health) => setSetupError(health.llm_configured ? null : 'llm_not_configured'),
      (error: ApiError) => setSetupError(error.code),
    )
  }, [])

  const phase: Phase = mic.listening
    ? 'listening'
    : chat.pending || loadingMenu
      ? 'processing'
      : voice.speaking
        ? 'speaking'
        : errorCode
          ? 'error'
          : 'idle'

  /** Any new action silences the last reply and clears the last problem. */
  function begin() {
    stopVoice()
    setErrorCode(null)
  }

  function send(message: string, retryId?: string) {
    begin()
    setText('')
    void chat.send(message, retryId)
  }

  function toggleMic() {
    if (mic.listening) return mic.stop()
    begin()
    setText('')
    mic.start()
  }

  async function showMenu() {
    begin()
    setLoadingMenu(true)
    try {
      const menu = await api.menuToday()
      const spoken = menu.meals
        .map((meal) => `${copy.meals[meal.meal_type]}: ${meal.items.join(', ')}`)
        .join('. ')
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

  function ask(question: string) {
    begin()
    chat.addReply({ text: question })
  }

  function showTicket(ticket: ComplaintPublic) {
    setTracking(false)
    begin()
    chat.addReply({
      text: `${ticket.ticket_code}: ${copy.statuses[ticket.status]}`,
      result: { type: 'complaint_status', data: ticket },
    })
  }

  return (
    // Only the conversation scrolls, so the newest card is never behind the dock.
    <div className="flex h-dvh flex-col">
      <Header
        copy={copy}
        language={language}
        soundOn={soundOn}
        canClear={chat.entries.length > 0 && !chat.pending}
        onLanguage={(next) => {
          begin()
          setLanguage(next)
        }}
        onSound={() => {
          if (soundOn) stopVoice()
          setSoundOn(!soundOn)
        }}
        onClear={() => {
          begin()
          chat.clear()
        }}
      />

      <main className="min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto flex min-h-full w-full max-w-2xl flex-col px-4 pt-2 pb-6">
        {setupError && (
          <p role="alert" className="mb-4 rounded-md bg-mirchi-pale px-4 py-2 text-mirchi">
            {errorText(copy, setupError)}
          </p>
        )}
        {chat.entries.length === 0 ? (
          <div className="mt-auto pb-2">
            <h2 className="max-w-[14ch] text-4xl leading-[1.1] font-bold text-balance sm:text-5xl">
              {copy.intro}
            </h2>
            <p className="mt-4">{copy.introHelp}</p>
            <ul className="mt-1">
              {copy.examples.map((example) => (
                <li key={example} className="text-lg font-medium text-enamel">
                  “{example}”
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <div className="mt-auto">
            <Transcript
              entries={chat.entries}
              pending={chat.pending}
              copy={copy}
              language={language}
              onSend={send}
            />
          </div>
        )}
        </div>
      </main>

      <Dock
        phase={phase}
        errorCode={errorCode}
        text={text}
        copy={copy}
        onTextChange={(next) => {
          setText(next)
          setErrorCode(null)
        }}
        onMic={toggleMic}
        onStopSpeaking={stopVoice}
        onSend={() => send(text.trim())}
        quickActions={[
          { label: copy.quickMenu, onClick: showMenu },
          { label: copy.quickReport, onClick: () => ask(copy.askProblem) },
          { label: copy.quickTrack, onClick: () => setTracking(true) },
          { label: copy.quickSuggest, onClick: () => ask(copy.askSuggestion) },
        ]}
      />

      {tracking && (
        <TrackDialog copy={copy} onFound={showTicket} onClose={() => setTracking(false)} />
      )}
    </div>
  )
}
