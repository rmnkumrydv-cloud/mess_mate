import { formatDay, type Copy } from '../../services/copy'
import type { Language, MenuResponse } from '../../types/api'

interface Props {
  menu: MenuResponse
  copy: Copy
  language: Language
}

/** The notice-board sheet. Shows only what the backend returned. */
export function MenuCard({ menu, copy, language }: Props) {
  return (
    <section
      aria-label={copy.menuTitle}
      className="border-t-4 border-haldi bg-white px-5 pt-3 pb-5 text-ink shadow-[0_2px_0_var(--color-wall-line)]"
    >
      <h3 className="mb-3 text-lg font-semibold">{formatDay(menu.date, language)}</h3>
      {menu.available ? (
        <dl className="grid gap-x-6 gap-y-4 sm:grid-flow-col sm:auto-cols-fr">
          {menu.meals.map((meal) => (
            <div key={meal.meal_type}>
              <dt className="flex items-baseline gap-2 border-b border-wall-line pb-1 font-semibold text-enamel">
                {copy.meals[meal.meal_type]}
                {meal.is_demo && (
                  <span className="text-sm font-normal text-ink-soft">{copy.demo}</span>
                )}
              </dt>
              <dd>
                <ul className="pt-1">
                  {meal.items.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </dd>
            </div>
          ))}
        </dl>
      ) : (
        <p>{copy.menuMissing}</p>
      )}
    </section>
  )
}
