import { useCallback, useEffect, useRef, useState } from 'react'

const START_TIMEOUT_MS = 4000

/** "MM-4K7R2X" read as a word is useless. Say it one character at a time. */
export function speakable(text: string): string {
  return text.replace(/\bMM-([A-Z0-9]+)\b/g, (_, body: string) => `M M, ${[...body].join(', ')}`)
}

/** Chrome stops long utterances after about 15 seconds, so speak sentence by sentence. */
export function sentences(text: string): string[] {
  return (text.match(/[^।.!?]+[।.!?]*["”’]*/g) ?? [text]).map((s) => s.trim()).filter(Boolean)
}

const isHindi = (text: string) => /[\u0900-\u097f]/.test(text)

function findVoice(prefix: string): SpeechSynthesisVoice | undefined {
  const matches = speechSynthesis
    .getVoices()
    .filter((voice) => voice.lang.toLowerCase().startsWith(prefix))
  // Android writes "en_IN", desktop writes "en-IN".
  return matches.find((voice) => /[-_]in$/i.test(voice.lang)) ?? matches[0]
}

export function useSpeechSynthesis(onError: (code: string) => void) {
  const supported = 'speechSynthesis' in window
  const [speaking, setSpeaking] = useState(false)
  const turn = useRef(0) // callbacks from an older, interrupted reply are ignored

  const stop = useCallback(() => {
    turn.current += 1
    if (supported) speechSynthesis.cancel()
    setSpeaking(false)
  }, [supported])

  const speak = useCallback(
    (text: string) => {
      if (!supported) return onError('voice-unsupported')
      stop()
      const prefix = isHindi(text) ? 'hi' : 'en'
      const voice = findVoice(prefix)
      // An empty list means "not loaded yet", so only trust a list with something in it.
      if (!voice && speechSynthesis.getVoices().length > 0) return onError('voice-missing')

      const thisTurn = turn.current
      const parts = sentences(speakable(text))
      const finish = (failed: boolean) => {
        if (turn.current !== thisTurn) return
        stop()
        if (failed) onError('voice-failed')
      }
      // Some browsers drop speech without any error event.
      const watchdog = window.setTimeout(() => finish(true), START_TIMEOUT_MS)

      parts.forEach((part, index) => {
        const utterance = new SpeechSynthesisUtterance(part)
        utterance.lang = `${prefix}-IN`
        if (voice) utterance.voice = voice
        utterance.onstart = () => window.clearTimeout(watchdog)
        utterance.onerror = () => {
          window.clearTimeout(watchdog)
          finish(true)
        }
        if (index === parts.length - 1) utterance.onend = () => finish(false)
        speechSynthesis.speak(utterance)
      })
      setSpeaking(true)
    },
    [supported, stop, onError],
  )

  useEffect(() => {
    if (!supported) return
    speechSynthesis.getVoices() // asks Chrome to start loading the list
    return () => speechSynthesis.cancel()
  }, [supported])

  return { supported, speaking, speak, stop }
}
