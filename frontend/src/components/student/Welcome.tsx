import type { Copy } from '../../services/copy'
import type { MealMenu } from '../../types/api'
import { mainDish } from '../thali/food'

/** Opens with the food, read from the database, not with a greeting. */
export function Welcome({ meal, copy }: { meal: MealMenu | null; copy: Copy }) {
  const star = meal && (mainDish(meal.items) ?? meal.items[0])
  return (
    <div className="my-auto">
      {meal && (
        <p className="text-lg text-enamel-soft">
          {copy.servedToday(copy.meals[meal.meal_type])}
          {meal.is_demo && ` (${copy.demo})`}
        </p>
      )}
      <h2 className="text-[clamp(2rem,9.5vw,2.6rem)] lg:text-[clamp(3.5rem,6vw,6rem)] leading-[1.04] font-extrabold text-balance">
        {star ?? copy.intro}
      </h2>
      <p className="mt-2 max-w-[34ch] text-lg leading-snug lg:mt-4 lg:text-xl">
        {meal ? copy.introMeal : copy.introHelp}
      </p>
    </div>
  )
}
