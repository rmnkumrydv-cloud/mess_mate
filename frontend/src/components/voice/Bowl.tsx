import { useEffect, useImperativeHandle, useRef, type Ref } from 'react'
import { drawBit, PLAIN_DAL, placeGarnish, type Food } from '../thali/food'
import { Ripples } from './ripples'

export type Phase = 'idle' | 'listening' | 'sending' | 'processing' | 'speaking' | 'error'

export interface BowlHandle {
  /** One spoken word: a drop in the middle, moving outward. */
  word: () => void
}

interface Props {
  ref?: Ref<BowlHandle>
  phase: Phase
  /** What is in the bowl. Changing it stirs the new food in. */
  food?: Food
  /** How loud the student is right now, 0 to 1. Read on every frame. */
  level: () => number
  className?: string
}

const PIXELS = 480
const STEP_MS = 1000 / 60

/**
 * MessMate's face. What moves the surface is what is really happening: the student's
 * voice pushes waves in from the rim, each word MessMate says drops in the middle, and
 * thinking is a ladle going round.
 */
export function Bowl({ ref, phase, food = PLAIN_DAL, level, className = '' }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const surface = useRef<Ripples | null>(null)
  const redrawStill = useRef<(() => void) | null>(null)
  const live = useRef({ phase, level, food, lastWord: 0 })

  useEffect(() => {
    live.current.phase = phase
    live.current.level = level
    if (phase === 'speaking') live.current.lastWord = performance.now()
  }, [phase, level])

  useEffect(() => {
    if (live.current.food === food) return
    live.current.food = food
    surface.current?.drop(0.5, 0.5, 24, 14)
    redrawStill.current?.()
  }, [food])

  useImperativeHandle(ref, () => ({
    word() {
      live.current.lastWord = performance.now()
      surface.current?.drop(0.5, 0.5, 26, 9)
    },
  }))

  useEffect(() => {
    const context = canvas.current?.getContext('2d')
    if (!context) return
    const ripples = new Ripples()
    surface.current = ripples
    const small = document.createElement('canvas')
    small.width = small.height = ripples.size
    const smallContext = small.getContext('2d')!
    const image = smallContext.createImageData(ripples.size, ripples.size)

    const colour = [...live.current.food.rgb] as [number, number, number]
    let shown = live.current.food
    let garnish = placeGarnish(shown)

    function draw() {
      const { food: wanted } = live.current
      if (wanted !== shown) {
        shown = wanted
        garnish = placeGarnish(shown)
      }
      wanted.rgb.forEach((c, i) => (colour[i] += (c - colour[i]) * 0.08))
      ripples.paint(image.data, colour)
      smallContext.putImageData(image, 0, 0)
      context!.clearRect(0, 0, PIXELS, PIXELS)
      context!.imageSmoothingQuality = 'high'
      context!.drawImage(small, 0, 0, PIXELS, PIXELS)
      for (const { bit, x, y, turn } of garnish) {
        const [leanX, leanY] = ripples.slope(x, y)
        context!.save()
        context!.translate(x * PIXELS + leanX * 0.9, y * PIXELS + leanY * 0.9)
        context!.rotate(turn + leanX * 0.02)
        drawBit(context!, bit, PIXELS * 0.036)
        context!.restore()
      }
    }

    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      // A still surface. The words beside the bowl say what is happening.
      redrawStill.current = () => {
        live.current.food.rgb.forEach((c, i) => (colour[i] = c))
        ripples.paint(image.data, colour)
        draw()
      }
      redrawStill.current()
      return
    }

    let frame = 0
    let last = performance.now()
    let owed = 0
    let nextIdleDrop = last + 600

    function tick(time: number) {
      frame = requestAnimationFrame(tick)
      owed = Math.min(owed + time - last, 100) // after a pause, do not race to catch up
      last = time
      while (owed >= STEP_MS) {
        owed -= STEP_MS
        disturb(time)
        ripples.step()
      }
      draw()
    }

    function disturb(time: number) {
      const { phase: now, level: loudness, lastWord } = live.current
      if (now === 'listening') {
        ripples.pushRim(loudness() * 2.1 * Math.sin(time / 60))
      } else if (now === 'processing') {
        const angle = time / 260
        ripples.drop(0.5 + 0.27 * Math.cos(angle), 0.5 + 0.27 * Math.sin(angle), 2.6, 7)
      } else if (now === 'speaking' && time - lastWord > 420) {
        // This voice does not report words, so keep a slow, even beat.
        live.current.lastWord = time
        ripples.drop(0.5, 0.5, 20, 9)
      } else if (now === 'idle' && time > nextIdleDrop) {
        nextIdleDrop = time + 2600
        ripples.drop(0.35 + Math.random() * 0.3, 0.35 + Math.random() * 0.3, 14, 6)
      }
    }

    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [])

  return (
    <span className={`steel block rounded-full p-[6.5%] ${className}`} aria-hidden="true">
      <canvas ref={canvas} width={PIXELS} height={PIXELS} className="block size-full rounded-full" />
    </span>
  )
}
