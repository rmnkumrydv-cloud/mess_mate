import { useCallback, useEffect, useRef, useState } from 'react'
import type { KitchenCopy } from '../components/kitchen/copy'
import type { AdminApi } from '../services/api'
import { ApiError } from '../services/api'
import type { Briefing, HeardIntent, Language } from '../types/api'
import { useLatest } from './useLatest'
import { useSpeechRecognition } from './useSpeechRecognition'
import { useSpeechSynthesis } from './useSpeechSynthesis'

/** What the cook did: a spoken or typed command, a button, or an answer in words. */
interface Input {
  intent: HeardIntent | 'done'
  text?: string
}

export interface Scene {
  stage: 'ready' | 'loading' | 'opening' | 'praise' | 'issue' | 'finished'
  /** What is being said now, also shown on screen. */
  line: string
  issue?: Briefing['issues'][number]
  position?: number
  total?: number
  /** The answer waiting for a yes. Nothing has been sent while this is set. */
  answer?: string
  briefing?: Briefing
}

const START: Scene = { stage: 'ready', line: '' }

/**
 * The kitchen's conversation. It reads like the conversation itself, because each
 * `await turn(...)` is one exchange: say a line, then wait for a voice, a button or
 * typed words, whichever comes first.
 */
export function useBriefing(
  api: AdminApi,
  language: Language,
  copy: KitchenCopy,
  handlers: { onWord: () => void; onSignedOut: () => void },
) {
  const [scene, setScene] = useState<Scene>(START)
  const [words, setWords] = useState('')
  const [errorCode, setErrorCode] = useState<string | null>(null)
  const [waiting, setWaiting] = useState(false) // the mic has closed without an answer
  const [thinking, setThinking] = useState(false)
  const settle = useRef<((input: Input) => void) | null>(null)
  const run = useRef(0)
  const latest = useLatest({ api, handlers })

  const voice = useSpeechSynthesis({ onError: setErrorCode, onWord: handlers.onWord })
  const mic = useSpeechRecognition(language, {
    onWords: setWords,
    onHeard: (text) => void hear(text),
    onError: (code) => {
      setWords('')
      setWaiting(true) // the question stays open; the cook may be busy stirring
      if (code !== 'mic-no-speech') setErrorCode(code)
    },
  })
  const { speak, stop: stopVoice } = voice
  const { start: openMic, stop: finishSpeaking, cancel: closeMic } = mic

  /** Words from the mic or the keyboard. The server decides if they are a command. */
  async function hear(text: string) {
    const mine = run.current
    setWaiting(false)
    setThinking(true)
    const intent = await latest.current.api.heard(text).then(
      (result) => result.intent,
      () => null,
    )
    setThinking(false)
    if (run.current !== mine) return
    setWords('')
    if (intent) return settle.current?.({ intent, text })
    setErrorCode('network')
    setWaiting(true)
  }

  const turn = useCallback(
    (line: string, listen: boolean) =>
      new Promise<Input>((resolve) => {
        settle.current = (input) => {
          settle.current = null
          stopVoice()
          closeMic()
          setWaiting(false)
          resolve(input)
        }
        setErrorCode(null)
        speak(line, () => {
          if (!listen) return settle.current?.({ intent: 'done' })
          window.setTimeout(() => settle.current && openMic(), 250)
        })
      }),
    [speak, stopVoice, openMic, closeMic],
  )

  const stop = useCallback(() => {
    run.current += 1
    settle.current = null
    stopVoice()
    closeMic()
    setWords('')
    setWaiting(false)
  }, [stopVoice, closeMic])

  const start = useCallback(async () => {
    stop()
    const mine = run.current
    const stopped = () => run.current !== mine
    setErrorCode(null)
    setScene({ stage: 'loading', line: '' })

    let briefing: Briefing
    try {
      briefing = await latest.current.api.briefing(language)
    } catch (error) {
      if (stopped()) return
      const code = error instanceof ApiError ? error.code : 'server_error'
      if (code === 'admin_unauthorized') return latest.current.handlers.onSignedOut()
      setErrorCode(code)
      return setScene(START)
    }
    if (stopped()) return

    let answered = 0
    const finish = async () => {
      const line = [copy.finished(answered), briefing.not_read ? copy.more(briefing.not_read) : '']
        .filter(Boolean)
        .join(' ')
      setScene({ stage: 'finished', line, briefing })
      await turn(line, false)
    }

    setScene({ stage: 'opening', line: briefing.opening, briefing })
    const { intent: first } = await turn(briefing.opening, false)
    if (stopped()) return
    if (first === 'stop') return finish()

    if (briefing.praise) {
      const { ids, spoken } = briefing.praise
      setScene({ stage: 'praise', line: spoken, briefing })
      const { intent } = await turn(spoken, false)
      if (stopped()) return
      // If this fails, the good news is simply read out again next time.
      void latest.current.api.praiseHeard(ids).catch(() => {})
      if (intent === 'stop') return finish()
      if (briefing.issues.length === 0) return finish()
    }
    if (briefing.issues.length === 0) return setScene({ stage: 'finished', line: briefing.opening, briefing })

    for (const [index, issue] of briefing.issues.entries()) {
      const count = issue.unanswered_people
      const base = { stage: 'issue' as const, issue, position: index + 1, total: briefing.issues.length, briefing }
      const question = `${issue.spoken} ${copy.ask(count)}`
      let line = question
      let answer: string | undefined

      for (;;) {
        if (stopped()) return
        setScene({ ...base, line, answer })
        const { intent, text } = await turn(line, true)
        if (stopped()) return
        if (intent === 'stop') return finish()
        if (intent === 'skip') break
        if (intent === 'repeat') continue

        if (intent === 'other' && text) {
          answer = text // a first answer, or a better one
          line = copy.readBack(text, count)
        } else if (answer === undefined) {
          line = copy.askAgain // a yes or no, before there is anything to send
        } else if (intent === 'no') {
          answer = undefined
          line = copy.ask(count)
        } else if (intent === 'yes') {
          try {
            const body = { complaint_ids: issue.unanswered_ids, note: answer, status: 'in_progress' as const }
            const { people } = await latest.current.api.replyToIssue(body)
            if (stopped()) return
            answered += people
            setScene({ ...base, line: copy.sent(people) })
            await turn(copy.sent(people), false)
            break
          } catch {
            line = copy.failed // sending the same answer again does no harm
          }
        }
      }
    }
    if (!stopped()) await finish()
  }, [copy, language, latest, stop, turn])

  // Keep the screen on: nobody in a kitchen has a clean hand to wake it.
  const running = ['opening', 'praise', 'issue'].includes(scene.stage)
  useEffect(() => {
    if (!running || !navigator.wakeLock) return
    const lock = navigator.wakeLock.request('screen').catch(() => null)
    return () => void lock.then((held) => held?.release())
  }, [running])

  useEffect(() => {
    const stopIfHidden = () => document.hidden && closeMic()
    document.addEventListener('visibilitychange', stopIfHidden)
    return () => document.removeEventListener('visibilitychange', stopIfHidden)
  }, [closeMic])
  useEffect(() => stop, [stop])

  return {
    scene,
    words,
    errorCode,
    waiting,
    thinking,
    running,
    progress: voice.progress,
    speaking: voice.speaking,
    listening: mic.listening,
    start,
    hear: (text: string) => {
      stopVoice()
      closeMic()
      void hear(text)
    },
    press: (intent: Input['intent']) => settle.current?.({ intent }),
    /** The bowl: finish speaking, or cut in and answer now. */
    tap: () => {
      if (mic.listening) return finishSpeaking()
      stopVoice()
      setErrorCode(null)
      setWaiting(false)
      openMic()
    },
    reset: () => {
      stop()
      setErrorCode(null)
      setScene(START)
    },
  }
}
