import { useCallback, useEffect, useRef } from 'react'

/**
 * How loud the student is, for the bowl. Speech recognition does not report loudness,
 * so on desktop Chrome this opens the mic a second time just to measure it. Phones let
 * only one thing use the mic, so there the level jumps each time a word arrives.
 *
 * Nothing is recorded or sent, and the stream closes with `active`.
 */
export function useMicLevel(active: boolean, words: string) {
  const analyser = useRef<AnalyserNode | null>(null)
  const lastWord = useRef(-Infinity)

  useEffect(() => {
    if (words) lastWord.current = performance.now()
  }, [words])

  useEffect(() => {
    const agent = (navigator as { userAgentData?: { mobile: boolean } }).userAgentData
    if (!active || !agent || agent.mobile || !navigator.mediaDevices) return
    let closed = false
    let close = () => {}
    navigator.mediaDevices.getUserMedia({ audio: true }).then(
      (stream) => {
        const context = new AudioContext()
        close = () => {
          stream.getTracks().forEach((track) => track.stop())
          void context.close()
          analyser.current = null
        }
        if (closed) return close()
        const node = context.createAnalyser()
        node.fftSize = 512
        context.createMediaStreamSource(stream).connect(node)
        analyser.current = node
      },
      () => {}, // no level then; recognition reports its own mic errors
    )
    return () => {
      closed = true
      close()
    }
  }, [active])

  return useCallback(() => {
    const sinceWord = performance.now() - lastWord.current
    const fromWords = sinceWord < 500 ? 1 - sinceWord / 500 : 0
    if (!analyser.current) return Math.max(0.06, fromWords)
    const samples = new Float32Array(analyser.current.fftSize)
    analyser.current.getFloatTimeDomainData(samples)
    const rms = Math.sqrt(samples.reduce((sum, v) => sum + v * v, 0) / samples.length)
    return Math.min(1, Math.max(0.06, rms * 9))
  }, [])
}
