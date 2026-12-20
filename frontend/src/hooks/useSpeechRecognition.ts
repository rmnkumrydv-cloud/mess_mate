import { useCallback, useEffect, useRef, useState } from 'react'
import type { Language } from '../types/api'
import { getRecognition, type Recognition } from '../types/speech'
import { useLatest } from './useLatest'

const ERROR_CODES: Record<string, string> = {
  'not-allowed': 'mic-denied',
  'service-not-allowed': 'mic-denied',
  'audio-capture': 'mic-missing',
  'no-speech': 'mic-no-speech',
  network: 'mic-network',
  'language-not-supported': 'mic-language',
}

interface Handlers {
  /** Everything heard so far. Called many times while the student speaks. */
  onWords: (text: string) => void
  /** The mic has closed with these words. */
  onHeard: (text: string) => void
  onError: (code: string) => void
}

/** One turn of listening. The mic closes on stop(), on silence, or when the page is
 *  hidden. This hook never opens it by itself. */
export function useSpeechRecognition(language: Language, handlers: Handlers) {
  const [listening, setListening] = useState(false)
  const active = useRef<Recognition | null>(null)
  const latest = useLatest(handlers)

  /** Finish: whatever was said is passed on. */
  const stop = useCallback(() => active.current?.stop(), [])

  /** Throw away what was said. */
  const cancel = useCallback(() => {
    const recognition = active.current
    active.current = null
    setListening(false)
    recognition?.abort()
  }, [])

  const start = useCallback(() => {
    if (active.current) return
    const SpeechRecognition = getRecognition()
    if (!SpeechRecognition) return latest.current.onError('mic-unsupported')
    if (!window.isSecureContext) return latest.current.onError('mic-insecure')

    const recognition = new SpeechRecognition()
    recognition.lang = language
    recognition.interimResults = true
    // Continuous mode repeats words on Android Chrome. One phrase per turn is reliable.
    recognition.continuous = false

    let heard = ''
    let failure: string | null = null

    recognition.onresult = (event) => {
      heard = Array.from(event.results, (result) => result[0].transcript).join(' ').trim()
      if (heard && active.current === recognition) latest.current.onWords(heard)
    }
    recognition.onerror = (event) => {
      if (event.error !== 'aborted') failure = ERROR_CODES[event.error] ?? 'mic-failed'
    }
    recognition.onend = () => {
      if (active.current !== recognition) return // cancelled
      active.current = null
      setListening(false)
      if (failure) latest.current.onError(failure)
      else if (heard) latest.current.onHeard(heard)
      else latest.current.onError('mic-no-speech')
    }

    try {
      recognition.start()
      active.current = recognition
      setListening(true)
    } catch {
      latest.current.onError('mic-failed')
    }
  }, [language, latest])

  useEffect(() => cancel, [cancel])

  return { listening, start, stop, cancel }
}
