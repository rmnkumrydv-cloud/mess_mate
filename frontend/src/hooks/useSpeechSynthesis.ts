import { useCallback, useEffect, useRef, useState } from 'react'
import { useLatest } from './useLatest'

const START_TIMEOUT_MS = 4000

/** How far the voice has got: which sentence, and how many of its letters are said. */
export interface Progress {
  sentence: number
  end: number
}

/** "MM-4K7R2X" read as a word is useless. Say it one character at a time. */
export function speakable(text: string): string {
  return text.replace(/\bMM-([A-Z0-9]+)\b/g, (_, body: string) => `M M, ${[...body].join(', ')}`)
}

/** Chrome stops long utterances after about 15 seconds, so speak sentence by sentence. */
export function sentences(text: string): string[] {
  return (text.match(/[^।.!?]+[।.!?]*["”’]*[।.]?/g) ?? [text]).map((s) => s.trim()).filter(Boolean)
}

const languageOf = (text: string) => (/[\u0900-\u097f]/.test(text) ? 'hi' : 'en')

function findVoice(prefix: string): SpeechSynthesisVoice | undefined {
  const matches = speechSynthesis
    .getVoices()
    .filter((voice) => voice.lang.toLowerCase().startsWith(prefix))
  // Android writes "en_IN", desktop writes "en-IN".
  return matches.find((voice) => /[-_]in$/i.test(voice.lang)) ?? matches[0]
}

interface Handlers {
  onError: (code: string) => void
  /** Called at each word, by voices that report words. */
  onWord?: () => void
}

export function useSpeechSynthesis(handlers: Handlers) {
  const [progress, setProgress] = useState<Progress | null>(null)
  const turn = useRef(0) // events from an older, interrupted reply are ignored
  const latest = useLatest(handlers)

  const stop = useCallback(() => {
    turn.current += 1
    window.speechSynthesis?.cancel()
    setProgress(null)
  }, [])

  /** Read aloud, then call onDone. onDone(false) means nothing could be heard.
   *  It is not called at all if stop() or another speak() cuts this one off. */
  const speak = useCallback(
    (text: string, onDone: (heard: boolean) => void) => {
      stop()
      const thisTurn = turn.current
      const finish = (heard: boolean, errorCode?: string) => {
        if (turn.current !== thisTurn) return
        stop()
        if (errorCode) latest.current.onError(errorCode)
        onDone(heard)
      }
      if (!('speechSynthesis' in window)) return finish(false, 'voice-unsupported')
      // Browsers refuse to speak before the first tap. That is not a fault to report.
      if (navigator.userActivation && !navigator.userActivation.hasBeenActive) return finish(false)

      const parts = sentences(text)
      const voices = parts.map((part) => findVoice(languageOf(part)))
      // An empty list means "not loaded yet", so only trust a list with something in it.
      if (voices.some((voice) => !voice) && speechSynthesis.getVoices().length > 0)
        return finish(false, 'voice-missing')

      // Some browsers drop speech without any error event.
      const watchdog = window.setTimeout(() => finish(false, 'voice-failed'), START_TIMEOUT_MS)
      parts.forEach((part, index) => {
        const words = speakable(part)
        const utterance = new SpeechSynthesisUtterance(words)
        utterance.lang = `${languageOf(part)}-IN`
        utterance.voice = voices[index] ?? null
        utterance.onstart = () => {
          window.clearTimeout(watchdog)
          if (turn.current === thisTurn) setProgress({ sentence: index, end: part.length })
        }
        utterance.onboundary = (event) => {
          if (turn.current !== thisTurn || event.name !== 'word') return
          latest.current.onWord?.()
          // With a ticket ID in it, what is said no longer lines up with what is shown.
          if (words !== part) return
          const space = part.indexOf(' ', event.charIndex)
          setProgress({ sentence: index, end: space === -1 ? part.length : space })
        }
        utterance.onerror = () => {
          window.clearTimeout(watchdog)
          finish(false, 'voice-failed')
        }
        if (index === parts.length - 1) utterance.onend = () => finish(true)
        speechSynthesis.speak(utterance)
      })
      setProgress({ sentence: 0, end: 0 })
    },
    [stop, latest],
  )

  useEffect(() => {
    window.speechSynthesis?.getVoices() // asks Chrome to start loading the list
    return () => window.speechSynthesis?.cancel()
  }, [])

  return { speaking: progress !== null, progress, speak, stop }
}
