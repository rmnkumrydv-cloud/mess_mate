import { useCallback, useEffect, useRef, useState } from 'react'
import type { Language } from '../types/api'
import { useLatest } from './useLatest'
import { useSpeechRecognition } from './useSpeechRecognition'
import { useSpeechSynthesis } from './useSpeechSynthesis'

interface Options {
  language: Language
  soundOn: boolean
  /** On: one press starts a conversation that takes turns. Off: one press, one message. */
  handsFree: boolean
  /** Send these words. */
  onSay: (text: string) => void
  /** Hands-free is off: show these words for checking and sending by hand. */
  onReview: (text: string) => void
  onError: (code: string) => void
  onWord: () => void
}

/** Time to read what was heard and stop it. Longer sentences get longer. */
const pauseBeforeSending = (text: string) =>
  Math.min(4000, 1500 + text.split(/\s+/).length * 120)

/** If a reply cannot be heard, leave time to read it before opening the mic. */
const readingTime = (text: string) => Math.min(6000, 1000 + text.length * 45)

/**
 * Taking turns:
 *
 *   listening -> sending (a visible pause) -> onSay ... reply() -> speaking -> listening
 *
 * It starts only when the student presses something, and ends when they press End, stay
 * silent twice, leave the page, or something fails.
 */
export function useTalk(options: Options) {
  const latest = useLatest(options)
  const [talking, setTalking] = useState(false)
  const [words, setWords] = useState('')
  const [countdownMs, setCountdownMs] = useState<number | null>(null)
  const inConversation = useRef(false)
  const silences = useRef(0)
  const timer = useRef(0)

  const setConversation = useCallback((on: boolean) => {
    inConversation.current = on
    setTalking(on)
  }, [])

  const clearTimer = useCallback(() => {
    window.clearTimeout(timer.current)
    setCountdownMs(null)
  }, [])

  const { speaking, progress, speak, stop: stopVoice } = useSpeechSynthesis({
    onError: options.onError,
    onWord: options.onWord,
  })

  const onHeard = (text: string) => {
    silences.current = 0
    if (!inConversation.current) {
      setWords('')
      return options.onReview(text)
    }
    const pause = pauseBeforeSending(text)
    setCountdownMs(pause)
    timer.current = window.setTimeout(() => {
      setCountdownMs(null)
      setWords('')
      latest.current.onSay(text)
    }, pause)
  }

  const onMicError = (code: string) => {
    setWords('')
    if (code === 'mic-no-speech' && inConversation.current) {
      silences.current += 1
      if (silences.current < 2) {
        timer.current = window.setTimeout(listen, 250) // give it one more chance
        return
      }
      setConversation(false)
      return options.onError('talk-ended')
    }
    setConversation(false)
    options.onError(code)
  }

  const mic = useSpeechRecognition(options.language, { onWords: setWords, onHeard, onError: onMicError })
  const { start: openMic, stop: finish, cancel: closeMic } = mic

  /** Open the mic now, cutting off anything being said or waiting to be sent. */
  const listen = useCallback(() => {
    clearTimer()
    stopVoice()
    setWords('')
    openMic()
  }, [clearTimer, stopVoice, openMic])

  /** The student pressed the bowl. */
  const start = useCallback(() => {
    silences.current = 0
    if (latest.current.handsFree) setConversation(true)
    listen()
  }, [latest, listen, setConversation])

  /** Silence everything for a moment, without ending the conversation. */
  const quiet = useCallback(() => {
    clearTimer()
    setWords('')
    stopVoice()
    closeMic()
  }, [clearTimer, stopVoice, closeMic])

  /** Everything stops and the mic closes. */
  const end = useCallback(() => {
    setConversation(false)
    quiet()
  }, [setConversation, quiet])

  /** Say this, then, in a conversation, listen for the answer. */
  const reply = useCallback(
    (text: string) => {
      const next = (heard: boolean) => {
        if (!inConversation.current) return
        // A short gap, so the mic does not catch the end of MessMate's own voice.
        timer.current = window.setTimeout(listen, heard ? 250 : readingTime(text))
      }
      if (latest.current.soundOn) speak(text, next)
      else next(false)
    },
    [latest, listen, speak],
  )

  /** Stop the countdown and hand the words over to be corrected. */
  const hold = useCallback(() => {
    const text = words
    clearTimer()
    setWords('')
    return text
  }, [words, clearTimer])

  useEffect(() => {
    const endIfHidden = () => document.hidden && end()
    document.addEventListener('visibilitychange', endIfHidden)
    return () => {
      document.removeEventListener('visibilitychange', endIfHidden)
      window.clearTimeout(timer.current)
    }
  }, [end])

  return {
    talking,
    words,
    countdownMs,
    listening: mic.listening,
    speaking,
    progress,
    start,
    finish,
    end,
    reply,
    hold,
    quiet,
    /** A button started this conversation, so take turns from the next reply on. */
    begin: useCallback(() => {
      end()
      silences.current = 0
      if (latest.current.handsFree) setConversation(true)
    }, [end, latest, setConversation]),
  }
}
