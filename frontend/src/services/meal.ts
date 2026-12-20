import type { MealType } from '../types/api'

/** The meal people are most likely thinking about, by hostel time. */
export function currentMeal(): MealType {
  const hour = Number(
    new Date().toLocaleString('en-GB', { timeZone: 'Asia/Kolkata', hour: '2-digit', hour12: false }),
  )
  if (hour >= 4 && hour < 11) return 'breakfast'
  return hour >= 11 && hour < 16 ? 'lunch' : 'dinner'
}

/** The whole site wears the colours of the meal. See [data-meal] in index.css. */
export function followMealColours() {
  const root = document.documentElement
  const apply = () => {
    root.dataset.meal = currentMeal()
    const colour = getComputedStyle(root).getPropertyValue('--color-enamel').trim()
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', colour)
  }
  apply()
  window.setInterval(apply, 60_000)
}
