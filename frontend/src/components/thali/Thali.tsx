import { useEffect, useRef, type ReactNode } from 'react'
import { drawFood, foodFor, mainDish } from './food'

interface Props {
  items: string[]
  /** For screen readers: what pressing a dish does. */
  labelFor: (dish: string) => string
  onDish: (dish: string) => void
  /** The big bowl in the middle. */
  children: ReactNode
}

const MOST = 6

/**
 * Today's meal on a steel plate, straight from the saved menu. Every dish around the
 * bowl is a button: press it and talk about it.
 */
export function Thali({ items, labelFor, onDish, children }: Props) {
  const inBowl = mainDish(items)
  const around = items.filter((item) => item !== inBowl).slice(0, MOST)
  // Nothing straight down, where the mic button is.
  const start = around.length % 2 ? -90 : -90 + 180 / around.length

  return (
    <div className="plate relative grid size-[min(92vw,47dvh,25rem)] place-items-center rounded-full lg:size-[min(42vw,54dvh,36rem)]">
      {children}
      <ul className="pointer-events-none absolute inset-0">
        {around.map((dish, index) => {
          const angle = ((start + (360 / around.length) * index) * Math.PI) / 180
          return (
            <li
              key={dish}
              className="pointer-events-auto absolute w-[27%] -translate-1/2"
              style={{ left: `${50 + Math.cos(angle) * 36}%`, top: `${50 + Math.sin(angle) * 33.5}%` }}
            >
              <button
                type="button"
                onClick={() => onDish(dish)}
                aria-label={labelFor(dish)}
                className="dish group flex w-full flex-col items-center pt-0 text-ink"
                style={{ animationDelay: `${index * 60}ms` }}
              >
                <DishPicture dish={dish} />
                <span className="mt-0.5 line-clamp-2 max-w-[84%] text-center text-[0.78rem] leading-[1.05] font-semibold text-balance lg:text-base">
                  {dish}
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

function DishPicture({ dish }: { dish: string }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const food = foodFor(dish)
  const inBowl = food.liquid || food.shape === 'chunks' || food.shape === 'balls'

  useEffect(() => {
    const context = canvas.current?.getContext('2d')
    if (context) drawFood(context, food, 200)
  }, [food])

  return (
    <span
      className={`block w-[80%] rounded-full transition-transform duration-200 group-hover:scale-108 group-active:scale-95 ${
        inBowl ? 'steel steel-small p-[6%]' : ''
      }`}
    >
      <canvas
        ref={canvas}
        width={200}
        height={200}
        aria-hidden="true"
        className={`block aspect-square w-full ${inBowl ? 'rounded-full bg-[#6b2d12]' : ''}`}
      />
    </span>
  )
}
