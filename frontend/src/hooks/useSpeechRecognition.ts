import { useCallback, useEffect, useRef, useState } from 'react'
import { getRecognition, type Recognition } from '../types/speech'
import type { Language } from '../types/api'

const ERROR_CODES: Record<string, string> = {
  'not-allowed': 'mic-denied',
  'service-not-allowed': 'mic-denied',
  'audio-capture': 'mic-missing',
  'no-speech': 'mic-no-speech',
  network: 'mic-network',
  'language-not-supported': 'mic-language',
}

/**
 * Push-to-talk. The mic opens only from start(), which runs only from a tap, and it
 * closes on a second tap, on silence, or as soon as the page is hidden.
 *
 * Nothing here sends a message. Recognised words go to onTranscript, which puts them
 * in the text box for the student to check.
 */
export function useSpeechRecognition(
  language: Language,
  onTranscript: (text: string) => void,
  onError: (code: string) => void,
) {
  const [listening, setListening] = useState(false)
  const active = useRef<Recognition | null>(null)

  const stop = useCallback(() => active.current?.stop(), [])

  const start = useCallback(() => {
    if (active.current) return
    const SpeechRecognition = getRecognition()
    if (!SpeechRecognition) return onError('mic-unsupported')
    if (!window.isSecureContext) return onError('mic-insecure')

    const recognition = new SpeechRecognition()
    recognition.lang = language
    recognition.interimResults = true
    // Continuous mode repeats words on Android Chrome. One phrase per tap is reliable.
    recognition.continuous = false

    let heard = ''
    let failure: string | null = null

    recognition.onresult = (event) => {
      heard = Array.from(event.results, (result) => result[0].transcript).join(' ').trim()
      if (heard) onTranscript(heard)
    }
    recognition.onerror = (event) => {
      if (event.error !== 'aborted') failure = ERROR_CODES[event.error] ?? 'mic-failed'
    }
    recognition.onend = () => {
      const wasAborted = active.current !== recognition
      active.current = null
      setListening(false)
      if (failure) onError(failure)
      else if (!heard && !wasAborted) onError('mic-no-speech')
    }

    try {
      recognition.start()
      active.current = recognition
      setListening(true)
    } catch {
      onError('mic-failed')
    }
  }, [language, onTranscript, onError])

  useEffect(() => {
    const close = () => {
      const recognition = active.current
      active.current = null
      recognition?.abort()
    }
    const closeIfHidden = () => document.hidden && close()
    document.addEventListener('visibilitychange', closeIfHidden)
    return () => {
      document.removeEventListener('visibilitychange', closeIfHidden)
      close()
    }
  }, [])

  return { supported: getRecognition() !== undefined, listening, start, stop }
}
