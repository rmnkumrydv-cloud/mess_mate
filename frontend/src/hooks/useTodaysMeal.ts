import { useEffect, useState } from 'react'
import { api } from '../services/api'
import { currentMeal } from '../services/meal'
import type { MealMenu } from '../types/api'

const CHECK_MS = 20_000

/** The meal being served now, from the saved menu, or null if it is not published.
 *  Checked again while the page is open, so a change in the kitchen shows up here. */
export function useTodaysMeal(): MealMenu | null {
  const [meal, setMeal] = useState<MealMenu | null>(null)

  useEffect(() => {
    function load() {
      if (document.hidden) return
      api.menuToday().then(
        (menu) => {
          const next = menu.meals.find((m) => m.meal_type === currentMeal()) ?? null
          // Keep the old object when nothing changed, so the plate is not redrawn.
          setMeal((old) => (JSON.stringify(old) === JSON.stringify(next) ? old : next))
        },
        () => {}, // the page already says when the server can't be reached
      )
    }
    load()
    const timer = window.setInterval(load, CHECK_MS)
    return () => window.clearInterval(timer)
  }, [])

  return meal
}
